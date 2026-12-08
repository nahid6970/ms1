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
        byId('imageUploadNewPreviews').textContent = '';
        byId('imageUploadNewSection').hidden = true;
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

    async function uploadAndRecordImage(file, preferredName = '') {
        const uploadUrl = await convexRequest('mutation', 'functions:generateUploadUrl', {});
        const uploadResponse = await fetch(uploadUrl, {
            method: 'POST',
            headers: { 'Content-Type': file.type || 'application/octet-stream' },
            body: file
        });
        const uploaded = await uploadResponse.json().catch(() => ({}));
        if (!uploadResponse.ok || !uploaded.storageId) {
            throw new Error(uploaded.errorMessage || `Could not upload image (${uploadResponse.status})`);
        }
        const url = await convexRequest('query', 'functions:getAttachmentUrl', { storageId: uploaded.storageId });
        if (!url) throw new Error('Convex did not return a public link for the image.');
        const name = file.name || preferredName || `pasted-image-${Date.now()}.png`;
        await convexRequest('mutation', 'functions:recordCellImageUpload', {
            storageId: uploaded.storageId,
            name,
            contentType: file.type || 'application/octet-stream',
            size: file.size
        });
        return { storageId: uploaded.storageId, url, name };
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
                const uploaded = await uploadAndRecordImage(file);
                addUploadedImagePreview(uploaded.name, uploaded.url);
            }
            setStatus(`Uploaded ${files.length} image${files.length === 1 ? '' : 's'}.`);
        } catch (error) {
            setStatus(error.message || 'Image upload failed.', true);
        } finally {
            uploading = false;
            input.disabled = false;
            input.value = '';
            if (!byId('imageUploadHistoryPanel').hidden) window.loadImageUploadHistory();
        }
    }

    window.toggleImageUploadHistory = () => {
        const panel = byId('imageUploadHistoryPanel');
        const button = byId('imageUploadHistoryToggle');
        panel.hidden = !panel.hidden;
        button.setAttribute('aria-expanded', String(!panel.hidden));
        if (!panel.hidden) window.loadImageUploadHistory();
    };

    window.loadImageUploadHistory = async () => {
        const results = byId('imageUploadResults');
        results.textContent = '';
        try {
            const uploads = await convexRequest('query', 'functions:listCellImageUploads', {});
            if (!uploads || !uploads.length) {
                results.textContent = 'No uploaded images yet.';
                results.classList.add('empty');
                return;
            }
            results.classList.remove('empty');
            uploads.forEach(addUploadResult);
        } catch (error) {
            results.textContent = error.message || 'Could not load image history.';
            results.classList.add('empty');
        }
    };

    function addUploadResult(upload) {
        const { name, url, storageId, size, uploadedAt } = upload;
        const row = document.createElement('div');
        row.className = 'image-upload-result';
        const details = document.createElement('div');
        details.className = 'image-upload-result-details';
        const title = document.createElement('strong');
        title.textContent = name;
        const meta = document.createElement('small');
        const date = new Date(uploadedAt);
        meta.textContent = `${formatFileSize(size)} · ${date.toLocaleString()}`;
        const link = document.createElement('a');
        if (url) {
            link.href = url;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.textContent = url;
            link.title = url;
        } else {
            link.textContent = 'File link unavailable';
        }
        const copy = document.createElement('button');
        copy.type = 'button';
        copy.className = 'settings-action-button';
        copy.textContent = 'Copy link';
        copy.addEventListener('click', async () => {
            try {
                if (!url) throw new Error('Image link is unavailable.');
                await navigator.clipboard.writeText(url);
                copy.textContent = 'Copied';
                setTimeout(() => { copy.textContent = 'Copy link'; }, 1400);
            } catch (_) {
                setStatus('Clipboard access was blocked. Select and copy the link directly.', true);
            }
        });
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'image-upload-delete';
        remove.textContent = 'Delete';
        remove.title = 'Delete this image from Convex storage';
        remove.addEventListener('click', async () => {
            if (!window.confirm(`Delete uploaded image “${name}”? Existing links to this file will stop working.`)) return;
            remove.disabled = true;
            try {
                const deletion = await convexRequest('mutation', 'functions:deleteCellImageUpload', { storageId });
                if (!deletion?.success) throw new Error('This upload was not found in the history. Refresh the list and try again.');
                row.remove();
                if (!byId('imageUploadResults').children.length) {
                    byId('imageUploadResults').textContent = 'No uploaded images yet.';
                    byId('imageUploadResults').classList.add('empty');
                }
                setStatus(`Deleted ${name}.`);
            } catch (error) {
                remove.disabled = false;
                setStatus(error.message || `Could not delete ${name}.`, true);
            }
        });
        details.append(title, meta, link);
        const actions = document.createElement('div');
        actions.className = 'image-upload-result-actions';
        actions.append(copy, remove);
        row.append(details, actions);
        byId('imageUploadResults').append(row);
    }

    function addUploadedImagePreview(fileName, url) {
        const section = byId('imageUploadNewSection');
        const row = document.createElement('div');
        row.className = 'image-upload-new-preview';
        const image = document.createElement('img');
        image.src = url;
        image.alt = fileName;
        image.loading = 'lazy';
        const details = document.createElement('div');
        details.className = 'image-upload-new-details';
        const name = document.createElement('strong');
        name.textContent = fileName;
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
        details.append(name, link, copy);
        row.append(image, details);
        byId('imageUploadNewPreviews').append(row);
        section.hidden = false;
    }

    function formatFileSize(size) {
        if (!Number.isFinite(size) || size < 0) return 'Unknown size';
        if (size < 1024) return `${size} B`;
        if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
        return `${(size / (1024 * 1024)).toFixed(1)} MB`;
    }

    function getImageClipboardFile(event) {
        const items = Array.from(event.clipboardData?.items || []);
        const imageItem = items.find(item => item.kind === 'file' && item.type.startsWith('image/'));
        const imageFile = imageItem?.getAsFile();
        if (imageFile) return imageFile;
        return Array.from(event.clipboardData?.files || []).find(file => file.type.startsWith('image/')) || null;
    }

    function getActiveCellPasteTarget(eventTarget) {
        const active = document.activeElement;
        if ((active?.tagName === 'INPUT' || active?.tagName === 'TEXTAREA') && active.closest('td[data-row][data-col]')) {
            const start = active.selectionStart ?? active.value.length;
            const end = active.selectionEnd ?? start;
            return { kind: 'input', element: active, start, end };
        }
        const preview = active?.matches?.('.markdown-preview.editing') && active.isContentEditable
            ? active
            : eventTarget?.closest?.('.markdown-preview.editing[contenteditable="true"]');
        if (preview && preview.isContentEditable && preview.closest('td[data-row][data-col]')) {
            const selection = window.getSelection();
            if (!selection?.rangeCount) return null;
            return { kind: 'contenteditable', element: preview, range: selection.getRangeAt(0).cloneRange() };
        }
        return null;
    }

    function insertUploadedImageUrl(target, url) {
        if (!target.element.isConnected) throw new Error('The cell closed before the image finished uploading.');
        if (target.kind === 'input') {
            const input = target.element;
            input.value = input.value.slice(0, target.start) + url + input.value.slice(target.end);
            const caret = target.start + url.length;
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.focus();
            if (input.setSelectionRange) input.setSelectionRange(caret, caret);
            return;
        }

        const preview = target.element;
        if (!preview.contains(target.range.startContainer)) throw new Error('The cell changed before the image finished uploading.');
        const textNode = document.createTextNode(url);
        target.range.deleteContents();
        target.range.insertNode(textNode);
        preview.focus();
        const selection = window.getSelection();
        const caretRange = document.createRange();
        caretRange.setStartAfter(textNode);
        caretRange.collapse(true);
        selection.removeAllRanges();
        selection.addRange(caretRange);

        const cell = preview.closest('td[data-row][data-col]');
        const input = cell?.querySelector('input, textarea');
        if (input) {
            input.value = extractRawText(preview);
            const rowIndex = Number(cell.dataset.row);
            const colIndex = Number(cell.dataset.col);
            const sheet = tableData.sheets[currentSheet];
            if (sheet?.rows?.[rowIndex]) {
                sheet.rows[rowIndex][colIndex] = input.value;
                clearTimeout(window.autoSaveTimeout);
                window.autoSaveTimeout = setTimeout(() => saveData(), 1000);
            }
            requestAnimationFrame(() => adjustCellHeightForMarkdown(cell));
        }
    }

    async function handleImageClipboardPaste(event) {
        const file = getImageClipboardFile(event);
        if (!file) return;
        const target = getActiveCellPasteTarget(event.target);
        if (!target) return;

        event.preventDefault();
        event.stopPropagation();
        event.stopImmediatePropagation();
        showToast('Uploading clipboard image…', 'info');
        try {
            const fallbackName = `pasted-image-${Date.now()}.${(file.type.split('/')[1] || 'png').replace('jpeg', 'jpg')}`;
            const uploaded = await uploadAndRecordImage(file, fallbackName);
            insertUploadedImageUrl(target, uploaded.url);
            showToast('Image uploaded and link pasted into the cell', 'success');
        } catch (error) {
            console.error('Could not upload clipboard image', error);
            showToast(error.message || 'Could not upload clipboard image', 'error');
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        document.addEventListener('paste', handleImageClipboardPaste, true);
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
