<?php

declare(strict_types=1);

namespace App\Http\Requests\Concerns;

trait NormalizesEmail
{
    protected function prepareForValidation(): void
    {
        $email = $this->input('email');

        // Non-strings (e.g. email[]=x) are left alone so the `string` rule rejects them with a 422.
        if (is_string($email)) {
            $this->merge(['email' => mb_strtolower(trim($email))]);
        }
    }
}
