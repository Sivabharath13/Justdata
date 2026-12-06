<?php

declare(strict_types=1);

namespace App\Http\Resources;

use App\Models\AnalysisJob;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

/**
 * Everything the results page renders for one analysis job.
 *
 * @mixin AnalysisJob
 */
class AnalysisResultResource extends JsonResource
{
    public static $wrap = null;

    /** @return array<string, mixed> */
    public function toArray(Request $request): array
    {
        return [
            'job' => new JobStatusResource($this->resource),
            'question' => $this->question,
            'dataset' => $this->dataset ? ['id' => $this->dataset->id, 'name' => $this->dataset->name] : null,
            'plan' => $this->plan?->only([
                'goal', 'target_column', 'params', 'user_method', 'chosen_method', 'verdict', 'reason', 'steps',
            ]),
            'result' => $this->result?->only(['method', 'tables', 'metrics', 'assumptions', 'warnings', 'code']),
            'charts' => $this->charts->map->only(['chart_type', 'title', 'spec'])->values(),
            'report' => $this->report?->only(['summary', 'body', 'caveats', 'follow_ups', 'grounding_passed', 'answered_by']),
            'cleaning' => $this->cleaningLogs->map->only(['step_no', 'action', 'column_name', 'rows_affected', 'detail'])->values(),
        ];
    }
}
