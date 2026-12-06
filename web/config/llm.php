<?php

declare(strict_types=1);

return [
    // base64 of 32 random bytes; the engine has the same value. Encrypts users' API keys.
    'settings_key' => env('LLM_SETTINGS_KEY', ''),

    // Set when engine/.env has a server-wide LLM key, so users without their own settings see it as on.
    'server_default' => env('LLM_SERVER_DEFAULT', ''),

    // Model names are examples for the picker; users can type any model their provider offers.
    'providers' => [
        'openrouter' => [
            'label' => 'OpenRouter',
            'blurb' => 'One key, hundreds of models (Gemini, Claude, GPT, Llama, Qwen).',
            'key_url' => 'https://openrouter.ai/keys',
            'models' => ['google/gemini-2.5-flash', 'google/gemini-2.5-pro', 'anthropic/claude-sonnet-4.5', 'openai/gpt-4.1-mini', 'qwen/qwen3-235b-a22b'],
        ],
        'gemini' => [
            'label' => 'Google Gemini',
            'blurb' => 'Direct Gemini API from Google AI Studio.',
            'key_url' => 'https://aistudio.google.com/apikey',
            'models' => ['gemini-2.5-flash', 'gemini-2.5-pro', 'gemini-2.5-flash-lite'],
        ],
        'custom' => [
            'label' => 'Custom (OpenAI-compatible)',
            'blurb' => 'Any HTTPS endpoint that speaks the OpenAI chat-completions API with tool calling.',
            'key_url' => null,
            'models' => [],
        ],
    ],
];
