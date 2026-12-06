<?php

declare(strict_types=1);

namespace App\Services;

use App\Models\User;
use App\Models\UserLlmSetting;
use RuntimeException;

/**
 * Saves a user's LLM choice. The API key is encrypted with AES-256-GCM (key LLM_SETTINGS_KEY),
 * bound to the user id as associated data, so a ciphertext copied to another row will not decrypt.
 * Format: "v1:" + base64(nonce[12] + ciphertext + tag[16]) - engine/app/llm/user_settings.py reads it.
 */
class LlmSettingsService
{
    private const CIPHER = 'aes-256-gcm';

    public function forUser(User $user): ?UserLlmSetting
    {
        return UserLlmSetting::query()->where('user_id', $user->id)->first();
    }

    /** @param array{provider: string, model: string, base_url?: ?string, enabled?: bool, api_key?: ?string, remove_key?: bool} $data */
    public function save(User $user, array $data): UserLlmSetting
    {
        $setting = $this->forUser($user) ?? new UserLlmSetting(['user_id' => $user->id]);
        $setting->user_id = $user->id;
        $setting->fill([
            'provider' => $data['provider'],
            'model' => trim($data['model']),
            'base_url' => $data['provider'] === 'custom' ? ($data['base_url'] ?? null) : null,
            'enabled' => (bool) ($data['enabled'] ?? false),
        ]);

        $key = trim((string) ($data['api_key'] ?? ''));
        if ($key !== '') {
            $setting->api_key_encrypted = $this->encrypt($key, $user->id);
            $setting->key_hint = substr($key, -4);
        } elseif ($data['remove_key'] ?? false) {
            $setting->api_key_encrypted = null;
            $setting->key_hint = null;
        }
        $setting->save();

        return $setting;
    }

    public function encrypt(string $plain, int $userId): string
    {
        $nonce = random_bytes(12);
        $tag = '';
        $cipher = openssl_encrypt($plain, self::CIPHER, $this->key(), OPENSSL_RAW_DATA, $nonce, $tag, "user:{$userId}");
        if ($cipher === false) {
            throw new RuntimeException('Could not encrypt the API key.');
        }

        return 'v1:'.base64_encode($nonce.$cipher.$tag);
    }

    public function decrypt(string $token, int $userId): ?string
    {
        if (! str_starts_with($token, 'v1:')) {
            return null;
        }
        $raw = base64_decode(substr($token, 3), true);
        if ($raw === false || strlen($raw) < 29) {
            return null;
        }
        $plain = openssl_decrypt(substr($raw, 12, -16), self::CIPHER, $this->key(), OPENSSL_RAW_DATA,
            substr($raw, 0, 12), substr($raw, -16), "user:{$userId}");

        return $plain === false ? null : $plain;
    }

    public function isConfigured(): bool
    {
        return strlen((string) base64_decode((string) config('llm.settings_key'), true)) === 32;
    }

    private function key(): string
    {
        $key = base64_decode((string) config('llm.settings_key'), true);
        if ($key === false || strlen($key) !== 32) {
            throw new RuntimeException('LLM_SETTINGS_KEY is missing or not 32 bytes (base64).');
        }

        return $key;
    }
}
