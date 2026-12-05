// Every browser request to the app goes through api(), so CSRF and JSON handling live in one place.

const csrfToken = () => document.querySelector('meta[name="csrf-token"]')?.content ?? '';

export class ApiError extends Error {
    constructor(status, body) {
        super(body?.message ?? `Request failed (${status})`);
        this.status = status;
        this.body = body;
    }
}

export async function api(path, { method = 'GET', body } = {}) {
    const headers = { Accept: 'application/json', 'X-CSRF-TOKEN': csrfToken() };
    const init = { method, headers, credentials: 'same-origin' };

    if (body instanceof FormData) {
        init.body = body;
    } else if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
        init.body = JSON.stringify(body);
    }

    const response = await fetch(path, init);
    const isJson = response.headers.get('Content-Type')?.includes('application/json');
    const data = isJson ? await response.json() : null;

    if (!response.ok) {
        throw new ApiError(response.status, data);
    }
    return data;
}
