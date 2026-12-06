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
            'blurb' => 'One key, hundreds of models (Gemini, Claude, GPT, DeepSeek). Free accounts can only use models ending in :free.',
            'key_url' => 'https://openrouter.ai/keys',
            // Checked against openrouter.ai/api/v1/models (tool calling) on 2026-12-06; models retire, so revisit.
            'models' => ['google/gemini-3.8-flash', 'nvidia/nemotron-3.5-super-vl:free', 'google/gemini-3.1-pro-preview', 'openai/gpt-5.4-mini', 'deepseek/deepseek-v4-flash', 'anthropic/claude-sonnet-5.5'],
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
