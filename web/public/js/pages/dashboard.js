// Dashboard: drag-and-drop upload. The file input stays the real form field; we only show the choice.

const zone = document.getElementById('dropzone');
const input = document.getElementById('file-input');
const title = document.getElementById('drop-title');
const hint = document.getElementById('drop-hint');
const actions = document.getElementById('upload-actions');

function formatSize(bytes) {
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function showChoice() {
    const file = input.files?.[0];
    if (!file) return;
    title.textContent = file.name;
    title.className = 'file-name';
    hint.textContent = `${formatSize(file.size)} · ready to upload`;
    actions.hidden = false;
}

if (zone && input) {
    input.addEventListener('change', showChoice);
    ['dragenter', 'dragover'].forEach((type) => zone.addEventListener(type, (event) => {
        event.preventDefault();
        zone.classList.add('dragging');
    }));
    ['dragleave', 'drop'].forEach((type) => zone.addEventListener(type, () => zone.classList.remove('dragging')));
    zone.addEventListener('drop', (event) => {
        event.preventDefault();
        if (event.dataTransfer?.files?.length) {
            input.files = event.dataTransfer.files;
            showChoice();
        }
    });
    document.getElementById('upload-form')?.addEventListener('submit', (event) => {
        const button = event.target.querySelector('button[type=submit]');
        if (button) {
            button.disabled = true;
            button.textContent = 'Uploading…';
        }
    });
}
