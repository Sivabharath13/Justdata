<?php

declare(strict_types=1);

namespace Tests\Feature\Jobs;

use App\Enums\JobStatus;
use App\Models\AnalysisJob;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class JobStatusApiTest extends TestCase
{
    use RefreshDatabase;

    private const PUBLIC_KEYS = [
        'id', 'type', 'status', 'progress', 'current_step', 'error_code', 'error',
        'created_at', 'started_at', 'finished_at', 'updated_at',
    ];

    public function test_owner_gets_exactly_the_documented_fields(): void
    {
        $job = AnalysisJob::factory()->status(JobStatus::Running)->create([
            'progress' => 40, 'current_step' => 'Step 2 of 5', 'attempts' => 1,
            'locked_by' => 'host:1:abcd1234', 'locked_at' => now(), 'started_at' => '2026-12-05 10:00:01',
        ]);

        $response = $this->actingAs($job->user)->getJson("/api/jobs/{$job->id}")->assertOk();

        $this->assertSame(self::PUBLIC_KEYS, array_keys($response->json()));
        $response->assertJson([
            'id' => $job->id, 'type' => 'noop', 'status' => 'running',
            'progress' => 40, 'current_step' => 'Step 2 of 5',
            'started_at' => '2026-12-05T10:00:01Z', 'finished_at' => null,
        ]);
    }

    public function test_other_users_get_404_not_403(): void
    {
        $job = AnalysisJob::factory()->create();

        $this->actingAs(User::factory()->create())
            ->getJson("/api/jobs/{$job->id}")
            ->assertNotFound();
    }

    public function test_missing_job_is_404(): void
    {
        $this->actingAs(User::factory()->create())->getJson('/api/jobs/999999')->assertNotFound();
    }

    public function test_non_numeric_id_is_404(): void
    {
        $this->actingAs(User::factory()->create())->getJson('/api/jobs/abc')->assertNotFound();
    }

    public function test_guest_gets_401_json(): void
    {
        $job = AnalysisJob::factory()->create();

        $this->getJson("/api/jobs/{$job->id}")->assertUnauthorized();
    }

    public function test_polling_is_rate_limited(): void
    {
        $job = AnalysisJob::factory()->create();
        $this->actingAs($job->user);

        for ($request = 1; $request <= 120; $request++) {
            $this->getJson("/api/jobs/{$job->id}")->assertOk();
        }

        $this->getJson("/api/jobs/{$job->id}")->assertTooManyRequests();
    }
}
