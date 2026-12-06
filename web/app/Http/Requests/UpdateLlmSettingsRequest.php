<?php

declare(strict_types=1);

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

class UpdateLlmSettingsRequest extends FormRequest
{
    /** @return array<string, mixed> */
    public function rules(): array
    {
        return [
            'provider' => ['required', 'string', Rule::in(array_keys(config('llm.providers')))],
            'model' => ['required', 'string', 'max:120', 'regex:/^[A-Za-z0-9._:\/@-]+$/'],
            'base_url' => ['nullable', 'required_if:provider,custom', 'url:https', 'max:255'],
            'api_key' => ['nullable', 'string', 'min:8', 'max:400', 'regex:/^\S+$/'],
            'remove_key' => ['sometimes', 'boolean'],
            'enabled' => ['sometimes', 'boolean'],
        ];
    }

    /** @return array<string, string> */
    public function messages(): array
    {
        return [
            'model.regex' => 'Use the model id exactly as your provider lists it, e.g. google/gemini-2.5-flash.',
            'api_key.regex' => 'The API key cannot contain spaces.',
            'base_url.url' => 'The endpoint must be an https:// URL.',
        ];
    }
}
