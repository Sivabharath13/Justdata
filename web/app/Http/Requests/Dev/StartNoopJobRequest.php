<?php

declare(strict_types=1);

namespace App\Http\Requests\Dev;

use Illuminate\Foundation\Http\FormRequest;

// Bounds match engine/app/jobs/payloads.py NoopPayloadV1.
class StartNoopJobRequest extends FormRequest
{
    /** @return array<string, mixed> */
    public function rules(): array
    {
        return [
            'steps' => ['required', 'integer', 'between:1,20'],
            'step_ms' => ['required', 'integer', 'between:0,5000'],
            'fail_at_step' => ['nullable', 'integer', 'min:1', 'lte:steps'],
        ];
    }
}
