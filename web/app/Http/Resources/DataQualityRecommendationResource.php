<?php

declare(strict_types=1);

namespace App\Http\Resources;

use App\Models\DataQualityRecommendation;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

/** @mixin DataQualityRecommendation */
class DataQualityRecommendationResource extends JsonResource
{
    public static $wrap = null;

    /** @return array<string, mixed> */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->id,
            'issue_type' => $this->issue_type,
            'column_name' => $this->column_name,
            'severity' => $this->severity,
            'title' => $this->title,
            'explanation' => $this->explanation,
            'evidence' => $this->evidence,
            // Keys and labels only; actions and params stay server-side.
            'options' => array_map(fn (array $option): array => [
                'key' => $option['key'] ?? null, 'label' => $option['label'] ?? null,
            ], $this->options ?? []),
            'suggested_option' => $this->suggested_option,
            'chosen_option' => $this->chosen_option,
            'worded_by' => $this->worded_by,
            'status' => $this->status->value,
            'decided_at' => $this->decided_at?->utc()->format('Y-m-d\TH:i:s\Z'),
        ];
    }
}
