<?php

declare(strict_types=1);

namespace App\Models;

use App\Enums\RecommendationStatus;
use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

// Written by the engine (M24). PHP only records the user's decision through DataQualityService;
// options and params are server-generated and never taken from a request.
class DataQualityRecommendation extends Model
{
    use HasFactory;

    public const SEVERITY_ORDER = ['high' => 0, 'medium' => 1, 'low' => 2];

    protected $guarded = ['*'];

    protected function casts(): array
    {
        return [
            'evidence' => 'array',
            'options' => 'array',
            'status' => RecommendationStatus::class,
            'decided_at' => 'datetime',
        ];
    }

    /** @return BelongsTo<Dataset, $this> */
    public function dataset(): BelongsTo
    {
        return $this->belongsTo(Dataset::class);
    }

    /** @return list<string> */
    public function optionKeys(): array
    {
        return array_values(array_map(fn (array $option): string => (string) ($option['key'] ?? ''), $this->options ?? []));
    }

    // Information-only notes (e.g. personal data) have no fix to apply.
    public function isActionable(): bool
    {
        return $this->optionKeys() !== [];
    }

    public function chosenLabel(): ?string
    {
        foreach ($this->options ?? [] as $option) {
            if (($option['key'] ?? null) === $this->chosen_option) {
                return (string) ($option['label'] ?? '');
            }
        }

        return null;
    }
}
