<?php

declare(strict_types=1);

namespace Database\Factories;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\User;
use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * @extends Factory<AnalysisJob>
 */
class AnalysisJobFactory extends Factory
{
    protected $model = AnalysisJob::class;

    /** @return array<string, mixed> */
    public function definition(): array
    {
        return [
            'user_id' => User::factory(),
            'type' => JobType::Noop,
            'payload' => ['v' => 1, 'steps' => 3, 'step_ms' => 0, 'fail_at_step' => null],
            'status' => JobStatus::Queued,
        ];
    }

    public function status(JobStatus $status): static
    {
        return $this->state(fn () => ['status' => $status]);
    }
}
