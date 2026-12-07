(() => {
    // Shared Convex deployment used by the companion extensions.
    const CONVEX_URL = 'https://joyous-stingray-672.convex.cloud';

    async function convexRequest(type, path, args) {
        const response = await fetch(`${CONVEX_URL}/api/${type}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path, args, format: 'json' })
        });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok || payload.status === 'error' || payload.errorMessage !== undefined) {
            throw new Error(payload.errorMessage || `Convex request failed (${response.status})`);
        }
        return payload.value;
    }

    const byId = id => document.getElementById(id);
    let uploading = false;

    window.openImageUploads = () => {
        byId('imageUploadModal').style.display = 'flex';
        byId('imageUploadInput').focus();
    };
    window.closeImageUploads = () => {
        if (!uploading) byId('imageUploadModal').style.display = 'none';
    };

    function setStatus(message, isError = false) {
        const status = byId('imageUploadStatus');
        status.textContent = message;
        status.classList.toggle('error', isError);
    }

    async function uploadFiles(fileList) {
        const files = Array.from(fileList || []);
        if (!files.length || uploading) return;
        const invalid = files.find(file => !file.type.startsWith('image/'));
        if (invalid) {
            setStatus(`${invalid.name} is not an image file.`, true);
            return;
        }

        uploading = true;
        const input = byId('imageUploadInput');
        input.disabled = true;
        const results = byId('imageUploadResults');
        setStatus(`Uploading ${files.length} image${files.length === 1 ? '' : 's'}…`);
        try {
            for (const file of files) {
                const uploadUrl = await convexRequest('mutation', 'functions:generateUploadUrl', {});
                const uploadResponse = await fetch(uploadUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': file.type || 'application/octet-stream' },
                    body: file
                });
                const uploaded = await uploadResponse.json().catch(() => ({}));
                if (!uploadResponse.ok || !uploaded.storageId) {
                    throw new Error(uploaded.errorMessage || `Could not upload ${file.name} (${uploadResponse.status})`);
                }
                const url = await convexRequest('query', 'functions:getAttachmentUrl', { storageId: uploaded.storageId });
                if (!url) throw new Error(`Convex did not return a public link for ${file.name}`);
                addUploadResult(file.name, url);
            }
            setStatus(`Uploaded ${files.length} image${files.length === 1 ? '' : 's'}.`);
        } catch (error) {
            setStatus(error.message || 'Image upload failed.', true);
        } finally {
            uploading = false;
            input.disabled = false;
            input.value = '';
        }
    }

    function addUploadResult(name, url) {
        const row = document.createElement('div');
        row.className = 'image-upload-result';
        const details = document.createElement('div');
        details.className = 'image-upload-result-details';
        const title = document.createElement('strong');
        title.textContent = name;
        const link = document.createElement('a');
        link.href = url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = url;
        link.title = url;
        const copy = document.createElement('button');
        copy.type = 'button';
        copy.className = 'settings-action-button';
        copy.textContent = 'Copy link';
        copy.addEventListener('click', async () => {
            try {
                await navigator.clipboard.writeText(url);
                copy.textContent = 'Copied';
                setTimeout(() => { copy.textContent = 'Copy link'; }, 1400);
            } catch (_) {
                setStatus('Clipboard access was blocked. Select and copy the link directly.', true);
            }
        });
        details.append(title, link);
        row.append(details, copy);
        byId('imageUploadResults').prepend(row);
    }

    document.addEventListener('DOMContentLoaded', () => {
        const zone = byId('imageUploadDropzone');
        const input = byId('imageUploadInput');
        input.addEventListener('change', () => uploadFiles(input.files));
        zone.addEventListener('dragover', event => {
            event.preventDefault();
            zone.classList.add('dragging');
        });
        zone.addEventListener('dragleave', event => {
            if (!zone.contains(event.relatedTarget)) zone.classList.remove('dragging');
        });
        zone.addEventListener('drop', event => {
            event.preventDefault();
            zone.classList.remove('dragging');
            uploadFiles(event.dataTransfer.files);
        });
        byId('imageUploadModal').addEventListener('click', event => {
            if (event.target.id === 'imageUploadModal') window.closeImageUploads();
        });
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && byId('imageUploadModal').style.display !== 'none') window.closeImageUploads();
        });
    });
})();
