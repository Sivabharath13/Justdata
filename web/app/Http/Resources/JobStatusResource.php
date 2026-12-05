<?php

declare(strict_types=1);

namespace App\Http\Resources;

use App\Models\AnalysisJob;
use Carbon\CarbonInterface;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

/**
 * Exactly the fields in docs/api-contract.md "GET /api/jobs/{job}".
 * Never add payload, locked_by, locked_at or attempts here.
 *
 * @mixin AnalysisJob
 */
class JobStatusResource extends JsonResource
{
    public static $wrap = null;

    /** @return array<string, mixed> */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->id,
            'type' => $this->type->value,
            'status' => $this->status->value,
            'progress' => $this->progress,
            'current_step' => $this->current_step,
            'error_code' => $this->error_code,
            'error' => $this->error,
            'created_at' => $this->isoUtc($this->created_at),
            'started_at' => $this->isoUtc($this->started_at),
            'finished_at' => $this->isoUtc($this->finished_at),
            'updated_at' => $this->isoUtc($this->updated_at),
        ];
    }

    private function isoUtc(?CarbonInterface $time): ?string
    {
        return $time?->copy()->utc()->format('Y-m-d\TH:i:s\Z');
    }
}
