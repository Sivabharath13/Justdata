<?php

declare(strict_types=1);

namespace App\Services;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\User;
use InvalidArgumentException;

/**
 * The only code that writes analysis_jobs from PHP: insert, approve and cancel (ADR 001 §5).
 * Status changes are compare-and-set UPDATEs; false means another writer won the race (-> 409).
 */
class JobService
{
    public const PAYLOAD_VERSION = 1;

    public const MAX_PAYLOAD_BYTES = 65_536;

    /** @param array<string, mixed> $payload */
    public function create(User $user, JobType $type, array $payload = [], ?int $datasetId = null, ?string $question = null): AnalysisJob
    {
        if (! $type->isAllowedIn(app()->environment())) {
            throw new InvalidArgumentException("Job type [{$type->value}] is not available in this environment.");
        }

        $payload = ['v' => self::PAYLOAD_VERSION] + $payload;
        if (strlen(json_encode($payload, JSON_THROW_ON_ERROR)) > self::MAX_PAYLOAD_BYTES) {
            throw new InvalidArgumentException('Job payload is larger than 64 KB.');
        }

        $job = new AnalysisJob;
        $job->forceFill([
            'user_id' => $user->id,
            'dataset_id' => $datasetId,
            'type' => $type,
            'question' => $question,
            'payload' => $payload,
            'status' => JobStatus::Queued,
        ])->save();

        return $job->refresh();
    }

    // M10 also stamps analysis_plans.approved_at in the same transaction.
    public function approve(AnalysisJob $job): bool
    {
        return $this->transition($job, [JobStatus::AwaitingApproval], [
            'status' => JobStatus::Queued->value,
            'attempts' => 0,
        ]);
    }

    public function cancel(AnalysisJob $job): bool
    {
        return $this->transition($job, JobStatus::cancellable(), [
            'status' => JobStatus::Cancelled->value,
            'locked_by' => null,
            'locked_at' => null,
            'finished_at' => now(),
        ]);
    }

    /**
     * @param  list<JobStatus>  $expected
     * @param  array<string, mixed>  $changes
     */
    private function transition(AnalysisJob $job, array $expected, array $changes): bool
    {
        $updated = AnalysisJob::query()
            ->whereKey($job->getKey())
            ->whereIn('status', array_map(fn (JobStatus $status) => $status->value, $expected))
            ->update($changes + ['updated_at' => now()]);

        $job->refresh();

        return $updated === 1;
    }
}
