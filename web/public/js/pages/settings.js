// Settings: switching provider updates model suggestions, the key link and the custom endpoint field.

const radios = [...document.querySelectorAll('#providers input[name=provider]')];
const model = document.getElementById('model');
const options = document.getElementById('model-options');
const chips = document.getElementById('model-chips');
const keyLink = document.getElementById('key-link');
const baseUrl = document.getElementById('base-url-field');

function parseModels(radio) {
    try {
        const models = JSON.parse(radio.dataset.models ?? '[]');
        return Array.isArray(models) ? models.filter((m) => typeof m === 'string') : [];
    } catch {
        return [];
    }
}

function update(radio, { userChanged = false } = {}) {
    const models = parseModels(radio);
    options.replaceChildren(...models.map((value) => Object.assign(document.createElement('option'), { value })));
    chips.replaceChildren(...models.map((value) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'suggestion mono';
        button.textContent = value;
        button.addEventListener('click', () => { model.value = value; model.focus(); });
        return button;
    }));
    if (userChanged && models.length && !models.includes(model.value)) model.value = models[0];

    const url = radio.dataset.keyUrl;
    keyLink.hidden = !url;
    if (url && url.startsWith('https://')) keyLink.href = url;
    baseUrl.hidden = radio.value !== 'custom';
}

radios.forEach((radio) => radio.addEventListener('change', () => update(radio, { userChanged: true })));
const checked = radios.find((radio) => radio.checked);
if (checked) update(checked);
