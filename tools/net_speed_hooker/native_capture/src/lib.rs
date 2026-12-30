//! Native Rust packet capture & parsing engine with a pre-allocated
//! lock-free SPSC circular ring buffer exported over C ABI for Python `ctypes`.
//!
//! Zero external crate dependencies — compiles fast offline on Windows.

use std::cell::UnsafeCell;
use std::collections::HashMap;
use std::ffi::CStr;
use std::os::raw::{c_char, c_void};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, RwLock};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

/// Compact 32-byte POD packet record shared across the Rust -> Python ring buffer.
#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct PacketRecord {
    pub size: u32,
    pub pid: u32,
    pub sport: u16,
    pub dport: u16,
    pub proto: u8,
    /// 0 = recv (inbound), 1 = sent (outbound)
    pub direction: u8,
    /// 0 = IPv4 (bytes 0..4 used), 1 = IPv6 (bytes 0..16 used)
    pub is_ipv6: u8,
    /// 1 = private/LAN/multicast/link-local, 0 = public/WAN
    pub is_lan: u8,
    pub remote_ip: [u8; 16],
}

/// Pre-allocated power-of-two lock-free SPSC ring buffer.
struct SpscRing {
    mask: usize,
    buf: Box<[UnsafeCell<PacketRecord>]>,
    head: AtomicUsize, // written by producer only
    tail: AtomicUsize, // written by consumer only
    dropped: AtomicU64,
}

unsafe impl Sync for SpscRing {}
unsafe impl Send for SpscRing {}

impl SpscRing {
    fn new(requested_cap: usize) -> Self {
        let cap = requested_cap.max(1024).next_power_of_two();
        let mut v = Vec::with_capacity(cap);
        for _ in 0..cap {
            v.push(UnsafeCell::new(PacketRecord::default()));
        }
        Self {
            mask: cap - 1,
            buf: v.into_boxed_slice(),
            head: AtomicUsize::new(0),
            tail: AtomicUsize::new(0),
            dropped: AtomicU64::new(0),
        }
    }

    #[inline]
    fn push(&self, rec: PacketRecord) -> bool {
        let head = self.head.load(Ordering::Relaxed);
        let tail = self.tail.load(Ordering::Acquire);
        if head.wrapping_sub(tail) > self.mask {
            self.dropped.fetch_add(1, Ordering::Relaxed);
            return false;
        }
        let slot = head & self.mask;
        unsafe {
            self.buf[slot].get().write(rec);
        }
        self.head.store(head.wrapping_add(1), Ordering::Release);
        true
    }

    #[inline]
    fn pop_batch(&self, out: &mut [PacketRecord]) -> usize {
        let tail = self.tail.load(Ordering::Relaxed);
        let head = self.head.load(Ordering::Acquire);
        let avail = head.wrapping_sub(tail);
        let n = avail.min(out.len());
        for i in 0..n {
            let slot = tail.wrapping_add(i) & self.mask;
            out[i] = unsafe { self.buf[slot].get().read() };
        }
        if n > 0 {
            self.tail.store(tail.wrapping_add(n), Ordering::Release);
        }
        n
    }
}

#[derive(Hash, Eq, PartialEq, Clone, Copy)]
struct FlowKey {
    lip: [u8; 16],
    lport: u16,
    rip: [u8; 16],
    rport: u16,
    proto: u8,
}

#[derive(Hash, Eq, PartialEq, Clone, Copy)]
struct PortKey {
    lip: [u8; 16],
    lport: u16,
    proto: u8,
}

struct FlowEntry {
    pid: u32,
    ts: Instant,
    deleted: bool,
}

struct PortEntry {
    pid: u32,
    ts: Instant,
}

struct FlowTable {
    tuples: HashMap<FlowKey, FlowEntry>,
    ports: HashMap<PortKey, PortEntry>,
}

impl FlowTable {
    fn new() -> Self {
        Self {
            tuples: HashMap::with_capacity(4096),
            ports: HashMap::with_capacity(1024),
        }
    }

    fn insert(
        &mut self,
        lip: [u8; 16],
        lport: u16,
        rip: [u8; 16],
        rport: u16,
        proto: u8,
        pid: u32,
        deleted: bool,
    ) {
        let now = Instant::now();
        if lport != 0 && rport != 0 && !is_all_zero(&lip) && !is_all_zero(&rip) {
            self.tuples.insert(
                FlowKey {
                    lip,
                    lport,
                    rip,
                    rport,
                    proto,
                },
                FlowEntry {
                    pid,
                    ts: now,
                    deleted,
                },
            );
        }
        if lport != 0 && !deleted {
            self.ports.insert(
                PortKey { lip, lport, proto },
                PortEntry { pid, ts: now },
            );
            if is_all_zero(&lip) {
                self.ports.insert(
                    PortKey {
                        lip: [0u8; 16],
                        lport,
                        proto,
                    },
                    PortEntry { pid, ts: now },
                );
            }
        }
    }

    #[inline]
    fn lookup(&self, lip: [u8; 16], lport: u16, rip: [u8; 16], rport: u16, proto: u8) -> u32 {
        if lport == 0 {
            return 0;
        }
        if let Some(e) = self.tuples.get(&FlowKey {
            lip,
            lport,
            rip,
            rport,
            proto,
        }) {
            return e.pid;
        }
        if let Some(e) = self.ports.get(&PortKey { lip, lport, proto }) {
            return e.pid;
        }
        if let Some(e) = self.ports.get(&PortKey {
            lip: [0u8; 16],
            lport,
            proto,
        }) {
            return e.pid;
        }
        0
    }

    fn prune(&mut self) {
        let now = Instant::now();
        self.tuples.retain(|_, v| {
            let age = now.duration_since(v.ts);
            if v.deleted {
                age < Duration::from_secs(15)
            } else {
                age < Duration::from_secs(120)
            }
        });
        self.ports
            .retain(|_, v| now.duration_since(v.ts) < Duration::from_secs(120));
    }
}

pub struct CaptureHandle {
    ring: Arc<SpscRing>,
    running: Arc<AtomicBool>,
    capturing: Arc<AtomicBool>,
    flow_active: Arc<AtomicBool>,
    last_error: Arc<Mutex<String>>,
    /// Guarded handles solely for WinDivertShutdown wakeup (threads close their own handle).
    net_wd: Arc<Mutex<usize>>,
    flow_wd: Arc<Mutex<usize>>,
    threads: Mutex<Vec<JoinHandle<()>>>,
}

impl CaptureHandle {
    fn set_error(&self, msg: impl Into<String>) {
        if let Ok(mut g) = self.last_error.lock() {
            *g = msg.into();
        }
    }
}

#[inline]
fn is_all_zero(ip: &[u8; 16]) -> bool {
    ip.iter().all(|&b| b == 0)
}

#[inline]
fn is_private_v4(ip: [u8; 4]) -> bool {
    match ip[0] {
        10 | 127 => true,
        169 => ip[1] == 254,
        172 => (16..=31).contains(&ip[1]),
        192 => ip[1] == 168,
        100 => (64..=127).contains(&ip[1]),
        224..=239 => true,
        255 => ip == [255, 255, 255, 255],
        _ => false,
    }
}

#[inline]
fn is_loopback_v4(ip: [u8; 4]) -> bool {
    ip[0] == 127
}

#[inline]
fn is_unspecified_v4(ip: [u8; 4]) -> bool {
    ip == [0, 0, 0, 0]
}

#[inline]
fn is_v4_mapped_v6(ip: &[u8; 16]) -> bool {
    ip[0..10] == [0; 10] && ip[10] == 0xff && ip[11] == 0xff
}

#[inline]
fn is_loopback_v6(ip: &[u8; 16]) -> bool {
    ip[0..15] == [0; 15] && ip[15] == 1
}

#[inline]
fn is_unspecified_v6(ip: &[u8; 16]) -> bool {
    is_all_zero(ip)
}

#[inline]
fn is_private_v6(ip: &[u8; 16]) -> bool {
    // fc00::/7, fe80::/10, ff00::/8
    (ip[0] & 0xfe) == 0xfc || (ip[0] == 0xfe && (ip[1] & 0xc0) == 0x80) || ip[0] == 0xff
}

/// Zero-allocation raw IPv4/IPv6 + TCP/UDP packet parser.
#[inline]
fn parse_packet_raw(
    raw: &[u8],
    is_outbound: bool,
) -> Option<(PacketRecord, [u8; 16], [u8; 16])> {
    if raw.is_empty() || raw.len() > 65535 {
        return None;
    }
    let version = raw[0] >> 4;
    let (src_ip, dst_ip, is_ipv6, proto, l4_off) = if version == 4 {
        if raw.len() < 20 {
            return None;
        }
        let ihl = ((raw[0] & 0x0f) as usize) * 4;
        if ihl < 20 || raw.len() < ihl {
            return None;
        }
        let s4 = [raw[12], raw[13], raw[14], raw[15]];
        let d4 = [raw[16], raw[17], raw[18], raw[19]];
        if is_loopback_v4(s4) || is_loopback_v4(d4) || is_unspecified_v4(s4) || is_unspecified_v4(d4)
        {
            return None;
        }
        let mut s16 = [0u8; 16];
        let mut d16 = [0u8; 16];
        s16[..4].copy_from_slice(&s4);
        d16[..4].copy_from_slice(&d4);
        (s16, d16, 0u8, raw[9], ihl)
    } else if version == 6 {
        if raw.len() < 40 {
            return None;
        }
        let mut s16 = [0u8; 16];
        let mut d16 = [0u8; 16];
        s16.copy_from_slice(&raw[8..24]);
        d16.copy_from_slice(&raw[24..40]);
        let mut next_hdr = raw[6];
        let mut off = 40usize;
        // Walk common IPv6 extension headers (capped to prevent pathological loops)
        for _ in 0..8 {
            match next_hdr {
                0 | 43 | 60 => {
                    if off + 2 > raw.len() {
                        break;
                    }
                    let hdr_len = ((raw[off + 1] as usize) + 1) * 8;
                    next_hdr = raw[off];
                    off += hdr_len;
                }
                44 => {
                    if off + 8 > raw.len() {
                        break;
                    }
                    next_hdr = raw[off];
                    off += 8;
                }
                _ => break,
            }
        }
        if is_v4_mapped_v6(&s16) && is_v4_mapped_v6(&d16) {
            let s4 = [s16[12], s16[13], s16[14], s16[15]];
            let d4 = [d16[12], d16[13], d16[14], d16[15]];
            if is_loopback_v4(s4)
                || is_loopback_v4(d4)
                || is_unspecified_v4(s4)
                || is_unspecified_v4(d4)
            {
                return None;
            }
            let mut ns = [0u8; 16];
            let mut nd = [0u8; 16];
            ns[..4].copy_from_slice(&s4);
            nd[..4].copy_from_slice(&d4);
            (ns, nd, 0u8, next_hdr, off)
        } else {
            if is_loopback_v6(&s16)
                || is_loopback_v6(&d16)
                || is_unspecified_v6(&s16)
                || is_unspecified_v6(&d16)
            {
                return None;
            }
            (s16, d16, 1u8, next_hdr, off)
        }
    } else {
        return None;
    };

    let (sport, dport) = if (proto == 6 || proto == 17) && raw.len() >= l4_off + 4 {
        (
            u16::from_be_bytes([raw[l4_off], raw[l4_off + 1]]),
            u16::from_be_bytes([raw[l4_off + 2], raw[l4_off + 3]]),
        )
    } else {
        (0u16, 0u16)
    };

    let (local_ip, remote_ip) = if is_outbound {
        (src_ip, dst_ip)
    } else {
        (dst_ip, src_ip)
    };
    let is_lan = if is_ipv6 == 0 {
        is_private_v4([remote_ip[0], remote_ip[1], remote_ip[2], remote_ip[3]]) as u8
    } else {
        is_private_v6(&remote_ip) as u8
    };

    let rec = PacketRecord {
        size: raw.len() as u32,
        pid: 0,
        sport,
        dport,
        proto,
        direction: if is_outbound { 1 } else { 0 },
        is_ipv6,
        is_lan,
        remote_ip,
    };
    Some((rec, local_ip, remote_ip))
}

#[cfg(windows)]
mod wd_native {
    use super::*;

    const INVALID_HANDLE_VALUE: *mut c_void = -1isize as *mut c_void;
    const WINDIVERT_LAYER_NETWORK: i32 = 0;
    const WINDIVERT_LAYER_FLOW: i32 = 2;
    const WINDIVERT_FLAG_SNIFF: u64 = 0x0001;
    const WINDIVERT_FLAG_RECV_ONLY: u64 = 0x0004;
    const WINDIVERT_EVENT_FLOW_DELETED: u8 = 2;
    const WINDIVERT_SHUTDOWN_BOTH: u32 = 3;

    type FnOpen =
        unsafe extern "C" fn(*const c_char, i32, i16, u64) -> *mut c_void;
    type FnRecv =
        unsafe extern "C" fn(*mut c_void, *mut u8, u32, *mut u32, *mut u8) -> i32;
    type FnShutdown = unsafe extern "C" fn(*mut c_void, u32) -> i32;
    type FnClose = unsafe extern "C" fn(*mut c_void) -> i32;

    extern "system" {
        fn LoadLibraryW(name: *const u16) -> *mut c_void;
        fn GetProcAddress(module: *mut c_void, proc_name: *const c_char) -> *mut c_void;
        fn GetLastError() -> u32;
    }

    #[derive(Clone, Copy)]
    pub struct WinDivertApi {
        pub open: FnOpen,
        pub recv: FnRecv,
        pub shutdown: FnShutdown,
        pub close: FnClose,
    }

    unsafe impl Send for WinDivertApi {}
    unsafe impl Sync for WinDivertApi {}

    pub fn load_api(dll_path: &str) -> Result<WinDivertApi, String> {
        let mut wide: Vec<u16> = dll_path.encode_utf16().collect();
        wide.push(0);
        unsafe {
            let hmod = LoadLibraryW(wide.as_ptr());
            if hmod.is_null() {
                return Err(format!("LoadLibraryW failed (err={}) for {}", GetLastError(), dll_path));
            }
            macro_rules! load_sym {
                ($name:literal, $ty:ty) => {{
                    let p = GetProcAddress(hmod, concat!($name, "\0").as_ptr() as *const c_char);
                    if p.is_null() {
                        return Err(format!("Missing symbol {} in WinDivert.dll", $name));
                    }
                    std::mem::transmute::<*mut c_void, $ty>(p)
                }};
            }
            Ok(WinDivertApi {
                open: load_sym!("WinDivertOpen", FnOpen),
                recv: load_sym!("WinDivertRecv", FnRecv),
                shutdown: load_sym!("WinDivertShutdown", FnShutdown),
                close: load_sym!("WinDivertClose", FnClose),
            })
        }
    }

    pub fn shutdown_handle(api: WinDivertApi, raw: usize) {
        if raw != 0 {
            unsafe {
                (api.shutdown)(raw as *mut c_void, WINDIVERT_SHUTDOWN_BOTH);
            }
        }
    }

    #[inline]
    fn flow_addr_to_ip16(words: [u32; 4]) -> [u8; 16] {
        let mut out = [0u8; 16];
        if words[1] == 0 && words[2] == 0 && words[3] == 0 {
            out[..4].copy_from_slice(&words[0].to_be_bytes());
        } else {
            out[0..4].copy_from_slice(&words[3].to_be_bytes());
            out[4..8].copy_from_slice(&words[2].to_be_bytes());
            out[8..12].copy_from_slice(&words[1].to_be_bytes());
            out[12..16].copy_from_slice(&words[0].to_be_bytes());
            if is_v4_mapped_v6(&out) {
                let v4 = [out[12], out[13], out[14], out[15]];
                out = [0u8; 16];
                out[..4].copy_from_slice(&v4);
            }
        }
        out
    }

    pub fn start_threads(
        handle: &CaptureHandle,
        api: WinDivertApi,
        filter: String,
        enable_flow: bool,
    ) -> Result<(), String> {
        let flow_table = Arc::new(RwLock::new(FlowTable::new()));

        let net_filter_c = std::ffi::CString::new(filter)
            .map_err(|_| "Invalid NUL byte in filter string".to_string())?;
        let net_h = unsafe {
            (api.open)(
                net_filter_c.as_ptr(),
                WINDIVERT_LAYER_NETWORK,
                0,
                WINDIVERT_FLAG_SNIFF,
            )
        };
        if net_h.is_null() || net_h == INVALID_HANDLE_VALUE {
            let err = unsafe { GetLastError() };
            return Err(format!("WinDivertOpen(NETWORK) failed (err={err})"));
        }
        if let Ok(mut g) = handle.net_wd.lock() {
            *g = net_h as usize;
        }
        handle.capturing.store(true, Ordering::Release);

        // Optional native FLOW layer PID tracker thread
        if enable_flow {
            let flow_filter_c = std::ffi::CString::new("true").unwrap();
            let fh = unsafe {
                (api.open)(
                    flow_filter_c.as_ptr(),
                    WINDIVERT_LAYER_FLOW,
                    0,
                    WINDIVERT_FLAG_SNIFF | WINDIVERT_FLAG_RECV_ONLY,
                )
            };
            if !fh.is_null() && fh != INVALID_HANDLE_VALUE {
                if let Ok(mut g) = handle.flow_wd.lock() {
                    *g = fh as usize;
                }
                handle.flow_active.store(true, Ordering::Release);
                let running = Arc::clone(&handle.running);
                let flow_active = Arc::clone(&handle.flow_active);
                let flow_wd = Arc::clone(&handle.flow_wd);
                let ft = Arc::clone(&flow_table);
                let fh_addr = fh as usize;
                let t = thread::Builder::new()
                    .name("ng-rust-flow".to_string())
                    .spawn(move || {
                        let mut addr = [0u8; 80];
                        let mut recv_len: u32 = 0;
                        let mut last_prune = Instant::now();
                        while running.load(Ordering::Relaxed) {
                            let ok = unsafe {
                                (api.recv)(
                                    fh_addr as *mut c_void,
                                    std::ptr::null_mut(),
                                    0,
                                    &mut recv_len,
                                    addr.as_mut_ptr(),
                                )
                            };
                            if ok == 0 {
                                break;
                            }
                            let event = addr[9];
                            let pid = u32::from_le_bytes([addr[32], addr[33], addr[34], addr[35]]);
                            if pid == 0 {
                                continue;
                            }
                            let lwords = [
                                u32::from_le_bytes([addr[36], addr[37], addr[38], addr[39]]),
                                u32::from_le_bytes([addr[40], addr[41], addr[42], addr[43]]),
                                u32::from_le_bytes([addr[44], addr[45], addr[46], addr[47]]),
                                u32::from_le_bytes([addr[48], addr[49], addr[50], addr[51]]),
                            ];
                            let rwords = [
                                u32::from_le_bytes([addr[52], addr[53], addr[54], addr[55]]),
                                u32::from_le_bytes([addr[56], addr[57], addr[58], addr[59]]),
                                u32::from_le_bytes([addr[60], addr[61], addr[62], addr[63]]),
                                u32::from_le_bytes([addr[64], addr[65], addr[66], addr[67]]),
                            ];
                            let lport = u16::from_le_bytes([addr[68], addr[69]]);
                            let rport = u16::from_le_bytes([addr[70], addr[71]]);
                            let proto = addr[72];
                            let lip = flow_addr_to_ip16(lwords);
                            let rip = flow_addr_to_ip16(rwords);
                            let deleted = event == WINDIVERT_EVENT_FLOW_DELETED;
                            if let Ok(mut w) = ft.write() {
                                w.insert(lip, lport, rip, rport, proto, pid, deleted);
                                if last_prune.elapsed() >= Duration::from_secs(10) {
                                    w.prune();
                                    last_prune = Instant::now();
                                }
                            }
                        }
                        flow_active.store(false, Ordering::Release);
                        if let Ok(mut g) = flow_wd.lock() {
                            *g = 0;
                        }
                        unsafe {
                            (api.close)(fh_addr as *mut c_void);
                        }
                    });
                if let Ok(th) = t {
                    if let Ok(mut vec) = handle.threads.lock() {
                        vec.push(th);
                    }
                }
            }
        }

        // Native NETWORK capture thread pushing compact PacketRecord structs into SPSC ring
        let ring = Arc::clone(&handle.ring);
        let running = Arc::clone(&handle.running);
        let capturing = Arc::clone(&handle.capturing);
        let flow_active = Arc::clone(&handle.flow_active);
        let net_wd = Arc::clone(&handle.net_wd);
        let ft_net = Arc::clone(&flow_table);
        let nh_addr = net_h as usize;
        let t = thread::Builder::new()
            .name("ng-rust-net".to_string())
            .spawn(move || {
                let mut pkt = vec![0u8; 65535];
                let mut addr = [0u8; 80];
                let mut recv_len: u32 = 0;
                while running.load(Ordering::Relaxed) {
                    let ok = unsafe {
                        (api.recv)(
                            nh_addr as *mut c_void,
                            pkt.as_mut_ptr(),
                            pkt.len() as u32,
                            &mut recv_len,
                            addr.as_mut_ptr(),
                        )
                    };
                    if ok == 0 {
                        break;
                    }
                    let bits = u64::from_le_bytes([
                        addr[8], addr[9], addr[10], addr[11], addr[12], addr[13], addr[14],
                        addr[15],
                    ]);
                    let loopback = ((bits >> 18) & 1) != 0;
                    if loopback {
                        continue;
                    }
                    let outbound = ((bits >> 17) & 1) != 0;
                    let n = (recv_len as usize).min(pkt.len());
                    if let Some((mut rec, lip, rip)) = parse_packet_raw(&pkt[..n], outbound) {
                        if flow_active.load(Ordering::Relaxed) {
                            let (lport, rport) = if outbound {
                                (rec.sport, rec.dport)
                            } else {
                                (rec.dport, rec.sport)
                            };
                            if let Ok(r) = ft_net.read() {
                                rec.pid = r.lookup(lip, lport, rip, rport, rec.proto);
                            }
                        }
                        ring.push(rec);
                    }
                }
                capturing.store(false, Ordering::Release);
                if let Ok(mut g) = net_wd.lock() {
                    *g = 0;
                }
                unsafe {
                    (api.close)(nh_addr as *mut c_void);
                }
            });
        match t {
            Ok(th) => {
                if let Ok(mut vec) = handle.threads.lock() {
                    vec.push(th);
                }
                Ok(())
            }
            Err(e) => {
                handle.capturing.store(false, Ordering::Release);
                if let Ok(mut g) = handle.net_wd.lock() {
                    *g = 0;
                }
                unsafe {
                    (api.close)(nh_addr as *mut c_void);
                }
                Err(format!("Failed spawning Rust net thread: {e}"))
            }
        }
    }
}

#[cfg(windows)]
static WD_API: Mutex<Option<wd_native::WinDivertApi>> = Mutex::new(None);

// ── C ABI Exports ────────────────────────────────────────────────────────────

#[no_mangle]
pub extern "C" fn ng_ring_create(capacity: usize) -> *mut CaptureHandle {
    let h = Box::new(CaptureHandle {
        ring: Arc::new(SpscRing::new(capacity)),
        running: Arc::new(AtomicBool::new(false)),
        capturing: Arc::new(AtomicBool::new(false)),
        flow_active: Arc::new(AtomicBool::new(false)),
        last_error: Arc::new(Mutex::new(String::new())),
        net_wd: Arc::new(Mutex::new(0)),
        flow_wd: Arc::new(Mutex::new(0)),
        threads: Mutex::new(Vec::new()),
    });
    Box::into_raw(h)
}

#[no_mangle]
pub extern "C" fn ng_ring_destroy(handle: *mut CaptureHandle) {
    if handle.is_null() {
        return;
    }
    ng_ring_stop_windivert(handle);
    unsafe {
        drop(Box::from_raw(handle));
    }
}

/// Parse raw IPv4/IPv6 packet bytes in Rust and push the parsed record into the ring buffer.
#[no_mangle]
pub extern "C" fn ng_ring_parse_push(
    handle: *mut CaptureHandle,
    raw_ptr: *const u8,
    raw_len: usize,
    is_outbound: u8,
    pid: u32,
) -> u8 {
    if handle.is_null() || raw_ptr.is_null() || raw_len == 0 {
        return 0;
    }
    let h = unsafe { &*handle };
    let raw = unsafe { std::slice::from_raw_parts(raw_ptr, raw_len) };
    if let Some((mut rec, _, _)) = parse_packet_raw(raw, is_outbound != 0) {
        rec.pid = pid;
        if h.ring.push(rec) { 1 } else { 0 }
    } else {
        0
    }
}

/// Pop up to `max_count` parsed records in a single zero-copy batch call.
#[no_mangle]
pub extern "C" fn ng_ring_pop_batch(
    handle: *mut CaptureHandle,
    out_ptr: *mut PacketRecord,
    max_count: usize,
) -> usize {
    if handle.is_null() || out_ptr.is_null() || max_count == 0 {
        return 0;
    }
    let h = unsafe { &*handle };
    let out = unsafe { std::slice::from_raw_parts_mut(out_ptr, max_count) };
    h.ring.pop_batch(out)
}

#[no_mangle]
pub extern "C" fn ng_ring_dropped(handle: *mut CaptureHandle) -> u64 {
    if handle.is_null() {
        return 0;
    }
    let h = unsafe { &*handle };
    h.ring.dropped.load(Ordering::Relaxed)
}

#[no_mangle]
pub extern "C" fn ng_ring_is_capturing(handle: *mut CaptureHandle) -> u8 {
    if handle.is_null() {
        return 0;
    }
    let h = unsafe { &*handle };
    if h.capturing.load(Ordering::Acquire) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn ng_ring_flow_active(handle: *mut CaptureHandle) -> u8 {
    if handle.is_null() {
        return 0;
    }
    let h = unsafe { &*handle };
    if h.flow_active.load(Ordering::Acquire) { 1 } else { 0 }
}

#[no_mangle]
pub extern "C" fn ng_ring_last_error(
    handle: *mut CaptureHandle,
    buf: *mut u8,
    buf_len: usize,
) -> usize {
    if handle.is_null() || buf.is_null() || buf_len == 0 {
        return 0;
    }
    let h = unsafe { &*handle };
    let msg = h.last_error.lock().map(|g| g.clone()).unwrap_or_default();
    let bytes = msg.as_bytes();
    let n = bytes.len().min(buf_len - 1);
    unsafe {
        std::ptr::copy_nonoverlapping(bytes.as_ptr(), buf, n);
        *buf.add(n) = 0;
    }
    n
}

#[no_mangle]
pub extern "C" fn ng_ring_start_windivert(
    handle: *mut CaptureHandle,
    dll_path: *const c_char,
    filter: *const c_char,
    enable_flow: u8,
) -> u8 {
    if handle.is_null() || dll_path.is_null() || filter.is_null() {
        return 0;
    }
    let h = unsafe { &*handle };
    if h.running.swap(true, Ordering::AcqRel) {
        return 1;
    }

    #[cfg(windows)]
    {
        let dll_str = match unsafe { CStr::from_ptr(dll_path) }.to_str() {
            Ok(s) => s,
            Err(_) => {
                h.running.store(false, Ordering::Release);
                h.set_error("Invalid UTF-8 in WinDivert.dll path");
                return 0;
            }
        };
        let flt_str = match unsafe { CStr::from_ptr(filter) }.to_str() {
            Ok(s) => s.to_string(),
            Err(_) => {
                h.running.store(false, Ordering::Release);
                h.set_error("Invalid UTF-8 in filter string");
                return 0;
            }
        };
        let api = match wd_native::load_api(dll_str) {
            Ok(a) => a,
            Err(e) => {
                h.running.store(false, Ordering::Release);
                h.set_error(e);
                return 0;
            }
        };
        if let Ok(mut g) = WD_API.lock() {
            *g = Some(api);
        }
        match wd_native::start_threads(h, api, flt_str, enable_flow != 0) {
            Ok(()) => 1,
            Err(e) => {
                h.running.store(false, Ordering::Release);
                h.set_error(e);
                0
            }
        }
    }

    #[cfg(not(windows))]
    {
        let _ = (dll_path, filter, enable_flow);
        h.running.store(false, Ordering::Release);
        h.set_error("Native WinDivert capture is only supported on Windows");
        0
    }
}

#[no_mangle]
pub extern "C" fn ng_ring_stop_windivert(handle: *mut CaptureHandle) {
    if handle.is_null() {
        return;
    }
    let h = unsafe { &*handle };
    h.running.store(false, Ordering::Release);

    #[cfg(windows)]
    {
        let api_opt = WD_API.lock().ok().and_then(|g| *g);
        if let Some(api) = api_opt {
            if let Ok(g) = h.net_wd.lock() {
                wd_native::shutdown_handle(api, *g);
            }
            if let Ok(g) = h.flow_wd.lock() {
                wd_native::shutdown_handle(api, *g);
            }
        }
    }

    if let Ok(mut threads) = h.threads.lock() {
        for th in threads.drain(..) {
            let _ = th.join();
        }
    }
    h.capturing.store(false, Ordering::Release);
    h.flow_active.store(false, Ordering::Release);
}