<?php

declare(strict_types=1);

namespace Tests\Feature\Datasets;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Enums\RecommendationStatus;
use App\Models\AnalysisJob;
use App\Models\DataQualityRecommendation;
use App\Models\Dataset;
use App\Models\User;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

class DataQualityTest extends TestCase
{
    use RefreshDatabase;

    private function decide(DataQualityRecommendation $rec, array $body, ?User $as = null)
    {
        $user = $as ?? $rec->dataset->user;

        return $this->actingAs($user)->patchJson(route('recommendations.update', [$rec->dataset_id, $rec->id]), $body);
    }

    public function test_guest_gets_401_on_every_route(): void
    {
        $rec = DataQualityRecommendation::factory()->create();

        $this->getJson(route('recommendations.index', $rec->dataset_id))->assertUnauthorized();
        $this->patchJson(route('recommendations.update', [$rec->dataset_id, $rec->id]), ['decision' => 'dismiss'])->assertUnauthorized();
        $this->postJson(route('recommendations.recheck', $rec->dataset_id))->assertUnauthorized();
    }

    public function test_other_users_dataset_is_404_even_with_an_invalid_body(): void
    {
        $rec = DataQualityRecommendation::factory()->create();
        $other = User::factory()->create();

        $this->actingAs($other)->getJson(route('recommendations.index', $rec->dataset_id))->assertNotFound();
        $this->decide($rec, ['decision' => 'apply', 'option' => 'fill_median'], $other)->assertNotFound();
        $this->decide($rec, ['decision' => 'nonsense'], $other)->assertNotFound();
        $this->actingAs($other)->postJson(route('recommendations.recheck', $rec->dataset_id))->assertNotFound();
        $this->assertSame(RecommendationStatus::Pending, $rec->fresh()->status);
    }

    public function test_recommendation_of_another_dataset_is_404(): void
    {
        $mine = Dataset::factory()->create();
        $foreign = DataQualityRecommendation::factory()->create();

        $this->actingAs($mine->user)
            ->patchJson(route('recommendations.update', [$mine->id, $foreign->id]), ['decision' => 'dismiss'])
            ->assertNotFound();
        $this->assertSame(RecommendationStatus::Pending, $foreign->fresh()->status);
    }

    public function test_index_lists_keys_and_labels_but_not_actions(): void
    {
        $rec = DataQualityRecommendation::factory()->create();

        $this->actingAs($rec->dataset->user)->getJson(route('recommendations.index', $rec->dataset_id))
            ->assertOk()
            ->assertJsonPath('data.0.options.0', ['key' => 'fill_median', 'label' => 'Fill with the median'])
            ->assertJsonPath('data.0.evidence.count', 3)
            ->assertJsonMissingPath('data.0.options.0.action')
            ->assertJsonMissingPath('data.0.options.0.params');
    }

    public function test_apply_records_the_decision(): void
    {
        $this->freezeSecond();
        $rec = DataQualityRecommendation::factory()->create();

        $this->decide($rec, ['decision' => 'apply', 'option' => 'drop_rows'])
            ->assertOk()
            ->assertJsonPath('status', 'applied')
            ->assertJsonPath('chosen_option', 'drop_rows');

        $rec->refresh();
        $this->assertSame(RecommendationStatus::Applied, $rec->status);
        $this->assertSame($rec->dataset->user_id, $rec->decided_by);
        $this->assertTrue($rec->decided_at->equalTo(now()));
    }

    public function test_dismiss_and_undo(): void
    {
        $rec = DataQualityRecommendation::factory()->create();

        $this->decide($rec, ['decision' => 'dismiss'])->assertOk()->assertJsonPath('status', 'dismissed');
        $this->decide($rec, ['decision' => 'reset'])->assertOk()->assertJsonPath('status', 'pending');

        $rec->refresh();
        $this->assertNull($rec->chosen_option);
        $this->assertNull($rec->decided_at);
        $this->assertNull($rec->decided_by);
    }

    public function test_second_decision_on_a_decided_recommendation_is_409(): void
    {
        $rec = DataQualityRecommendation::factory()->create();

        $this->decide($rec, ['decision' => 'apply', 'option' => 'fill_median'])->assertOk();
        $this->decide($rec, ['decision' => 'dismiss'])->assertStatus(409);
        $this->decide(DataQualityRecommendation::factory()->create(['check_key' => 'x']), ['decision' => 'reset'])->assertStatus(409);
        $this->assertSame('fill_median', $rec->fresh()->chosen_option);
    }

    /** @return array<string, array{array<string, mixed>, string}> */
    public static function invalidBodies(): array
    {
        return [
            'no decision' => [[], 'decision'],
            'unknown decision' => [['decision' => 'delete'], 'decision'],
            'apply without option' => [['decision' => 'apply'], 'option'],
            'option not offered' => [['decision' => 'apply', 'option' => 'drop_column'], 'option'],
            'option too long' => [['decision' => 'apply', 'option' => str_repeat('x', 41)], 'option'],
            'option not a string' => [['decision' => 'apply', 'option' => ['fill_median']], 'option'],
        ];
    }

    #[DataProvider('invalidBodies')]
    public function test_invalid_requests_are_422(array $body, string $field): void
    {
        $rec = DataQualityRecommendation::factory()->create();

        $this->decide($rec, $body)->assertUnprocessable()->assertJsonValidationErrors($field);
        $this->assertSame(RecommendationStatus::Pending, $rec->fresh()->status);
    }

    public function test_information_only_note_cannot_be_applied_but_can_be_dismissed(): void
    {
        $rec = DataQualityRecommendation::factory()->informationOnly()->create();

        $this->decide($rec, ['decision' => 'apply', 'option' => 'anything'])
            ->assertUnprocessable()->assertJsonValidationErrors('decision');
        $this->decide($rec, ['decision' => 'dismiss'])->assertOk();
    }

    public function test_decisions_never_touch_the_stored_dataset(): void
    {
        $rec = DataQualityRecommendation::factory()->create();
        $table = $rec->dataset->dataTableName();
        Schema::create($table, function (Blueprint $blueprint): void {
            $blueprint->integer('age')->nullable();
        });
        DB::table($table)->insert([['age' => 30], ['age' => null], ['age' => 41]]);

        $this->decide($rec, ['decision' => 'apply', 'option' => 'fill_median'])->assertOk();

        $this->assertSame([30, null, 41], DB::table($table)->pluck('age')->map(fn ($v) => $v === null ? null : (int) $v)->all());
    }

    public function test_recheck_queues_one_quality_job(): void
    {
        $dataset = Dataset::factory()->create();

        $first = $this->actingAs($dataset->user)->postJson(route('recommendations.recheck', $dataset))
            ->assertStatus(202)->json('job_id');
        $second = $this->actingAs($dataset->user)->postJson(route('recommendations.recheck', $dataset))
            ->assertStatus(202)->json('job_id');

        $this->assertSame($first, $second);
        $job = AnalysisJob::findOrFail($first);
        $this->assertSame(JobType::Quality, $job->type);
        $this->assertSame(JobStatus::Queued, $job->status);
        $this->assertSame(['v' => 1], $job->payload);
    }

    public function test_recheck_needs_a_ready_dataset(): void
    {
        $dataset = Dataset::factory()->create(['status' => 'ingesting']);

        $this->actingAs($dataset->user)->postJson(route('recommendations.recheck', $dataset))->assertUnprocessable();
        $this->assertSame(0, AnalysisJob::count());
    }

    public function test_decisions_are_rate_limited(): void
    {
        $rec = DataQualityRecommendation::factory()->informationOnly()->create();
        for ($i = 0; $i < 60; $i++) {
            $this->decide($rec, ['decision' => 'reset']);
        }

        $this->decide($rec, ['decision' => 'reset'])->assertTooManyRequests();
    }

    public function test_dataset_page_shows_escaped_suggestions(): void
    {
        $rec = DataQualityRecommendation::factory()->create(['title' => '<script>alert(1)</script> in age']);

        $this->actingAs($rec->dataset->user)->get(route('datasets.show', $rec->dataset_id))
            ->assertOk()
            ->assertSee('Fix suggestions')
            ->assertSee('&lt;script&gt;alert(1)&lt;/script&gt; in age', false)
            ->assertDontSee('<script>alert(1)</script>', false)
            ->assertSee('Fill with the median');
    }

    public function test_table_columns_match_the_engine_ddl(): void
    {
        // Same list as engine/tests/quality/test_repository.py RECOMMENDATIONS_DDL.
        $this->assertSame([
            'id', 'dataset_id', 'check_key', 'issue_type', 'column_name', 'severity', 'title', 'explanation',
            'evidence', 'options', 'suggested_option', 'chosen_option', 'worded_by', 'status', 'decided_at',
            'decided_by', 'created_at', 'updated_at',
        ], Schema::getColumnListing('data_quality_recommendations'));
    }

    public function test_deleting_the_dataset_removes_its_recommendations(): void
    {
        $rec = DataQualityRecommendation::factory()->create();

        $this->actingAs($rec->dataset->user)->delete(route('datasets.destroy', $rec->dataset_id));

        $this->assertSame(0, DataQualityRecommendation::count());
    }
}
