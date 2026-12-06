<?php

declare(strict_types=1);

namespace App\Services;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Enums\RecommendationStatus;
use App\Models\AnalysisJob;
use App\Models\DataQualityRecommendation;
use App\Models\Dataset;
use App\Models\User;

/**
 * M24: records the user's decision on a data quality recommendation. No data is changed here:
 * the engine replays applied fixes on its in-memory working copy, and ds_{id} is never written.
 */
class DataQualityService
{
    public function __construct(private readonly JobService $jobs) {}

    // Compare-and-set; false means another request already changed it (-> 409).
    public function decide(DataQualityRecommendation $recommendation, User $user, string $decision, ?string $option = null): bool
    {
        [$expected, $changes] = match ($decision) {
            'apply' => [[RecommendationStatus::Pending], [
                'status' => RecommendationStatus::Applied->value, 'chosen_option' => $option,
                'decided_at' => now(), 'decided_by' => $user->id,
            ]],
            'dismiss' => [[RecommendationStatus::Pending], [
                'status' => RecommendationStatus::Dismissed->value, 'chosen_option' => null,
                'decided_at' => now(), 'decided_by' => $user->id,
            ]],
            'reset' => [[RecommendationStatus::Applied, RecommendationStatus::Dismissed], [
                'status' => RecommendationStatus::Pending->value, 'chosen_option' => null,
                'decided_at' => null, 'decided_by' => null,
            ]],
        };

        $updated = DataQualityRecommendation::query()
            ->whereKey($recommendation->getKey())
            ->whereIn('status', array_map(fn (RecommendationStatus $status) => $status->value, $expected))
            ->update($changes + ['updated_at' => now()]);
        $recommendation->refresh();

        return $updated === 1;
    }

    // One re-check at a time per dataset: an active one is returned instead of queueing another.
    public function recheck(User $user, Dataset $dataset): AnalysisJob
    {
        $active = $dataset->jobs()
            ->where('type', JobType::Quality->value)
            ->whereIn('status', [JobStatus::Queued->value, JobStatus::Running->value])
            ->latest('id')
            ->first();

        return $active ?? $this->jobs->create($user, JobType::Quality, [], datasetId: $dataset->id);
    }
}
