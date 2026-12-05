<?php

declare(strict_types=1);

namespace App\Http\Requests;

use App\Http\Requests\Concerns\NormalizesEmail;
use Closure;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rules\Password;

class RegisterRequest extends FormRequest
{
    use NormalizesEmail;

    // bcrypt silently ignores everything after 72 bytes, so longer passwords would be weaker than they look.
    public const MAX_PASSWORD_BYTES = 72;

    /** @return array<string, mixed> */
    public function rules(): array
    {
        return [
            'name' => ['required', 'string', 'max:120'],
            'email' => ['required', 'string', 'email', 'max:190', 'unique:users,email'],
            'password' => ['required', 'string', 'confirmed', Password::defaults(), $this->maxBytesRule()],
        ];
    }

    private function maxBytesRule(): Closure
    {
        return function (string $attribute, mixed $value, Closure $fail): void {
            if (is_string($value) && strlen($value) > self::MAX_PASSWORD_BYTES) {
                $fail('The password must be at most 72 bytes (fewer characters if it uses accents or emoji).');
            }
        };
    }
}
