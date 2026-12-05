<?php

declare(strict_types=1);

namespace Tests\Feature\Datasets;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\Dataset;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class AnalysisTest extends TestCase
{
    use RefreshDatabase;

    private function analysisFor(Dataset $dataset, JobStatus $status = JobStatus::Queued): AnalysisJob
    {
        return AnalysisJob::factory()->for($dataset->user)->create([
            'dataset_id' => $dataset->id,
            'type' => JobType::Analyze,
            'question' => 'What drives revenue?',
            'payload' => ['v' => 1, 'options' => ['require_approval' => false, 'language' => 'en']],
            'status' => $status,
        ]);
    }

    public function test_guest_cannot_ask_or_read_results(): void
    {
        $dataset = Dataset::factory()->create();
        $job = $this->analysisFor($dataset);

        $this->post(route('analyses.store', $dataset), ['question' => 'What drives revenue?'])
            ->assertRedirect('/login');
        $this->getJson(route('analyses.result', $job))->assertUnauthorized();
    }

    public function test_asking_queues_an_analyze_job(): void
    {
        $dataset = Dataset::factory()->create();

        $response = $this->actingAs($dataset->user)
            ->post(route('analyses.store', $dataset), ['question' => 'What drives revenue?']);

        $job = AnalysisJob::firstOrFail();
        $response->assertRedirect(route('analyses.show', $job));
        $this->assertSame(JobType::Analyze, $job->type);
        $this->assertSame('What drives revenue?', $job->question);
        $this->assertSame($dataset->id, $job->dataset_id);
    }

    public function test_question_is_validated(): void
    {
        $dataset = Dataset::factory()->create();

        $this->actingAs($dataset->user)
            ->post(route('analyses.store', $dataset), ['question' => 'hi'])
            ->assertSessionHasErrors('question');
        $this->assertSame(0, AnalysisJob::count());
    }

    public function test_cannot_ask_before_dataset_is_ready(): void
    {
        $dataset = Dataset::factory()->create(['status' => 'ingesting']);

        $this->actingAs($dataset->user)
            ->post(route('analyses.store', $dataset), ['question' => 'What drives revenue?'])
            ->assertSessionHasErrors('question');
        $this->assertSame(0, AnalysisJob::count());
    }

    public function test_other_user_cannot_ask_or_see_analysis(): void
    {
        $dataset = Dataset::factory()->create();
        $job = $this->analysisFor($dataset);
        $other = User::factory()->create();

        $this->actingAs($other)
            ->post(route('analyses.store', $dataset), ['question' => 'What drives revenue?'])
            ->assertNotFound();
        $this->actingAs($other)->get(route('analyses.show', $job))->assertNotFound();
        $this->actingAs($other)->getJson(route('analyses.result', $job))->assertNotFound();
    }

    public function test_owner_sees_analysis_page_and_result_json(): void
    {
        $dataset = Dataset::factory()->create();
        $job = $this->analysisFor($dataset, JobStatus::Done);

        $this->actingAs($dataset->user)->get(route('analyses.show', $job))
            ->assertOk()
            ->assertSee('What drives revenue?');
        $this->actingAs($dataset->user)->getJson(route('analyses.result', $job))
            ->assertOk()
            ->assertJsonPath('question', 'What drives revenue?');
    }
}
