<?php

declare(strict_types=1);

namespace Tests\Feature\Jobs;

use App\Enums\JobStatus;
use App\Models\AnalysisJob;
use App\Models\User;
use Illuminate\Database\Eloquent\MassAssignmentException;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Schema;
use Tests\TestCase;

class AnalysisJobSchemaTest extends TestCase
{
    use RefreshDatabase;

    // Drift guard: the same literal list is asserted in engine/tests/test_schema_contract.py.
    private const CONTRACT_COLUMNS = [
        'id', 'user_id', 'dataset_id', 'type', 'question', 'payload', 'status', 'progress',
        'current_step', 'attempts', 'locked_by', 'locked_at', 'started_at', 'finished_at',
        'error_code', 'error', 'created_at', 'updated_at',
    ];

    public function test_columns_match_the_contract(): void
    {
        $this->assertSame(self::CONTRACT_COLUMNS, Schema::getColumnListing('analysis_jobs'));
    }

    public function test_defaults_are_queued_with_zero_progress_and_attempts(): void
    {
        $job = AnalysisJob::factory()->create()->refresh();

        $this->assertSame(JobStatus::Queued, $job->status);
        $this->assertSame(0, $job->progress);
        $this->assertSame(0, $job->attempts);
    }

    public function test_jobs_are_deleted_with_their_user(): void
    {
        $job = AnalysisJob::factory()->create();

        $job->user->delete();

        $this->assertModelMissing($job);
    }

    public function test_internal_fields_are_hidden_from_serialization(): void
    {
        $array = AnalysisJob::factory()->create()->toArray();

        foreach (['payload', 'locked_by', 'locked_at', 'attempts'] as $hidden) {
            $this->assertArrayNotHasKey($hidden, $array);
        }
    }

    public function test_nothing_is_mass_assignable(): void
    {
        $this->expectException(MassAssignmentException::class);

        new AnalysisJob(['status' => 'done', 'user_id' => User::factory()->create()->id]);
    }
}
