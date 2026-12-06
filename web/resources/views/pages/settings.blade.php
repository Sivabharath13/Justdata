@extends('layouts.app')

@section('title', 'AI & settings')

@push('scripts')
    <script type="module" src="{{ asset('js/pages/settings.js') }}"></script>
@endpush

@php($current = old('provider', $setting?->provider ?? 'openrouter'))
@php($on = $setting !== null && $setting->enabled && $setting->hasKey())

@section('content')
    <header class="page-header">
        <div class="titles">
            <h1>AI &amp; settings</h1>
            <p class="subtitle">Choose the model that acts as your senior data analyst. It plans the analysis and explains the result; code computes every number.</p>
        </div>
    </header>

    <div class="card engine-status">
        <span class="dot {{ $on ? 'on' : '' }}"></span>
        <div style="flex:1">
            <strong>{{ $on ? 'AI analyst is on' : 'Using the built-in rules' }}</strong>
            <p class="muted small">
                @if ($on)
                    New questions are answered by {{ $providers[$setting->provider]["label"] ?? $setting->provider }} · <span class="mono">{{ $setting->model }}</span>. If the model is unreachable, the built-in rules answer instead.
                @else
                    Questions are answered by fixed rules. Add a provider, model and API key below to switch on the AI analyst.
                @endif
            </p>
        </div>
    </div>

    @unless ($encryptionReady)
        <div class="alert alert-warning" style="margin-top:1rem"><x-icon name="alert" /><p>Key storage is not set up on the server (LLM_SETTINGS_KEY), so API keys cannot be saved yet.</p></div>
    @endunless

    <form method="POST" action="{{ route('settings.update') }}" class="stack-lg" style="margin-top:1.5rem" id="settings-form" autocomplete="off">
        @csrf
        @method('PUT')

        <section class="card">
            <div class="card-header"><h2>1. Provider</h2></div>
            <div class="provider-grid" id="providers">
                @foreach ($providers as $id => $provider)
                    <label class="provider">
                        <input type="radio" name="provider" value="{{ $id }}" @checked($current === $id) data-models="{{ json_encode($provider['models']) }}" data-key-url="{{ $provider['key_url'] }}">
                        <strong>{{ $provider['label'] }}</strong>
                        <span>{{ $provider['blurb'] }}</span>
                    </label>
                @endforeach
            </div>
            @error('provider') <p class="field-error" style="margin-top:.5rem">{{ $message }}</p> @enderror

            <div class="field" id="base-url-field" style="margin-top:1.1rem" @if ($current !== 'custom') hidden @endif>
                <label class="label" for="base_url">Endpoint URL</label>
                <input id="base_url" name="base_url" type="url" placeholder="https://api.example.com/v1" value="{{ old('base_url', $setting?->base_url) }}">
                <p class="hint">Must be https and speak the OpenAI chat-completions API with tool calling.</p>
                @error('base_url') <p class="field-error">{{ $message }}</p> @enderror
            </div>
        </section>

        <section class="card">
            <div class="card-header"><h2>2. Model</h2></div>
            <div class="field">
                <label class="label" for="model">Model id</label>
                <input id="model" name="model" type="text" list="model-options" required maxlength="120" placeholder="e.g. google/gemini-3.8-flash" value="{{ old('model', $setting?->model) }}">
                <datalist id="model-options"></datalist>
                <div class="suggestions" id="model-chips" style="margin-top:.4rem"></div>
                <p class="hint">Pick a suggestion or type any model id your provider lists. Choose one that supports tool calling; faster models answer quicker, larger models reason better.</p>
                @error('model') <p class="field-error">{{ $message }}</p> @enderror
            </div>
        </section>

        <section class="card">
            <div class="card-header"><h2>3. API key</h2><a class="small" id="key-link" href="#" target="_blank" rel="noopener noreferrer" hidden>Get a key ↗</a></div>
            @if ($setting?->hasKey())
                <div class="key-saved"><x-icon name="key" />A key ending in <span class="mono">{{ $setting->key_hint }}</span> is saved. Leave the field empty to keep it.</div>
            @endif
            <div class="field" style="margin-top:1rem">
                <label class="label" for="api_key">{{ $setting?->hasKey() ? 'Replace key' : 'API key' }}</label>
                <input id="api_key" name="api_key" type="password" autocomplete="new-password" spellcheck="false" placeholder="{{ $setting?->hasKey() ? '••••••••••••' : 'Paste your key' }}">
                @error('api_key') <p class="field-error">{{ $message }}</p> @enderror
                <p class="hint"><x-icon name="shield" style="width:13px;height:13px;vertical-align:-2px" /> Stored encrypted (AES-256-GCM) and never shown again. Only the analysis engine decrypts it, to call your provider. Your data is sent as a profile and small masked samples, never the full file.</p>
            </div>
            @if ($setting?->hasKey())
                <label class="checkbox" style="margin-top:.8rem"><input type="checkbox" name="remove_key" value="1"> Remove the saved key</label>
            @endif
        </section>

        <section class="card">
            <label class="switch">
                <input type="checkbox" name="enabled" value="1" @checked(old('enabled', $setting?->enabled ?? true))>
                Use the AI analyst for new questions
            </label>
            <p class="hint" style="margin-top:.4rem">Turn off to use the built-in rules without deleting your key.</p>
        </section>

        <div class="row">
            <span class="spacer"></span>
            <button type="submit" class="button button-lg"><x-icon name="check" />Save settings</button>
        </div>
    </form>
@endsection
