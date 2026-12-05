<?php

declare(strict_types=1);

namespace Tests\Feature\Jobs;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\User;
use App\Services\JobService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use InvalidArgumentException;
use Tests\TestCase;

class JobServiceTest extends TestCase
{
    use RefreshDatabase;

    private JobService $jobs;

    protected function setUp(): void
    {
        parent::setUp();
        $this->jobs = new JobService;
    }

    public function test_create_queues_a_versioned_payload(): void
    {
        $user = User::factory()->create();

        $job = $this->jobs->create($user, JobType::Noop, ['steps' => 2], question: 'Why?');

        $this->assertSame(JobStatus::Queued, $job->status);
        $this->assertSame(JobType::Noop, $job->type);
        $this->assertSame(['v' => 1, 'steps' => 2], $job->payload);
        $this->assertSame($user->id, $job->user_id);
        $this->assertSame('Why?', $job->question);
    }

    public function test_payload_version_cannot_be_overridden(): void
    {
        $job = $this->jobs->create(User::factory()->create(), JobType::Noop, ['v' => 99]);

        $this->assertSame(1, $job->payload['v']);
    }

    public function test_create_rejects_payload_over_64_kb(): void
    {
        $this->expectException(InvalidArgumentException::class);

        $this->jobs->create(User::factory()->create(), JobType::Noop, ['blob' => str_repeat('x', 65_536)]);
    }

    public function test_noop_jobs_are_refused_in_production(): void
    {
        $this->app['env'] = 'production';
        $this->expectException(InvalidArgumentException::class);

        $this->jobs->create(User::factory()->create(), JobType::Noop);
    }

    public function test_cancel_moves_a_running_job_to_cancelled_and_clears_the_lease(): void
    {
        $job = AnalysisJob::factory()->status(JobStatus::Running)->create(['locked_by' => 'w:1:abc', 'locked_at' => now()]);

        $this->assertTrue($this->jobs->cancel($job));

        $this->assertSame(JobStatus::Cancelled, $job->status);
        $this->assertNull($job->locked_by);
        $this->assertNotNull($job->finished_at);
    }

    public function test_cancel_loses_the_race_against_a_finished_job(): void
    {
        $job = AnalysisJob::factory()->status(JobStatus::Queued)->create();
        $stale = clone $job;
        AnalysisJob::whereKey($job->id)->update(['status' => JobStatus::Done->value]);

        $this->assertFalse($this->jobs->cancel($stale));
        $this->assertSame(JobStatus::Done, $stale->status);
    }

    public function test_approve_requeues_and_resets_attempts(): void
    {
        $job = AnalysisJob::factory()->status(JobStatus::AwaitingApproval)->create(['attempts' => 2]);

        $this->assertTrue($this->jobs->approve($job));

        $this->assertSame(JobStatus::Queued, $job->status);
        $this->assertSame(0, $job->refresh()->attempts);
    }

    public function test_approve_only_works_from_awaiting_approval(): void
    {
        $job = AnalysisJob::factory()->status(JobStatus::Running)->create();

        $this->assertFalse($this->jobs->approve($job));
        $this->assertSame(JobStatus::Running, $job->status);
    }
}
