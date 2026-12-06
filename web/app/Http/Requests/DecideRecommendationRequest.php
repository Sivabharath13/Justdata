<?php

declare(strict_types=1);

namespace App\Http\Requests;

use App\Models\DataQualityRecommendation;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Support\Facades\Gate;
use Illuminate\Validation\Validator;

// The client sends only a decision and an option key. Action, column and params always come from
// the stored, engine-generated recommendation.
class DecideRecommendationRequest extends FormRequest
{
    // Ownership first (404), so validation messages never reveal another user's data.
    public function authorize(): bool
    {
        Gate::authorize('view', $this->route('dataset'));

        return true;
    }

    /** @return array<string, mixed> */
    public function rules(): array
    {
        return [
            'decision' => ['required', 'string', 'in:apply,dismiss,reset'],
            'option' => ['required_if:decision,apply', 'nullable', 'string', 'max:40'],
        ];
    }

    /** @return list<callable> */
    public function after(): array
    {
        return [function (Validator $validator): void {
            if ($validator->errors()->isNotEmpty() || $this->input('decision') !== 'apply') {
                return;
            }
            $recommendation = $this->route('recommendation');
            if (! $recommendation instanceof DataQualityRecommendation || ! $recommendation->isActionable()) {
                $validator->errors()->add('decision', 'This note has no fix to apply.');
            } elseif (! in_array($this->input('option'), $recommendation->optionKeys(), true)) {
                $validator->errors()->add('option', 'Pick one of the offered fixes.');
            }
        }];
    }
}
