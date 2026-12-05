<?php

declare(strict_types=1);

namespace Tests\Feature\Jobs;

use App\Enums\JobStatus;
use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\User;
use Illuminate\Contracts\Console\Kernel;
use Illuminate\Foundation\Testing\RefreshDatabase;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

class DevJobsTest extends TestCase
{
    use RefreshDatabase;

    public function test_demo_page_loads_its_module_and_has_no_inline_script(): void
    {
        $html = $this->actingAs(User::factory()->create())->get('/dev/jobs')->assertOk()->getContent();

        $this->assertStringContainsString('<script type="module" src="'.asset('js/pages/dev-jobs.js').'"></script>', $html);
        $this->assertSame(0, preg_match('/<script(?![^>]*\bsrc=)[^>]*>/i', $html), 'inline <script> found');
    }

    public function test_guest_is_redirected_from_demo_page(): void
    {
        $this->get('/dev/jobs')->assertRedirect(route('login'));
    }

    public function test_starting_a_noop_job_queues_it_for_the_current_user(): void
    {
        $user = User::factory()->create();

        $id = $this->actingAs($user)
            ->postJson('/dev/jobs', ['steps' => 3, 'step_ms' => 100, 'fail_at_step' => 2])
            ->assertCreated()
            ->json('id');

        $job = AnalysisJob::findOrFail($id);
        $this->assertSame($user->id, $job->user_id);
        $this->assertSame(JobType::Noop, $job->type);
        $this->assertSame(JobStatus::Queued, $job->status);
        $this->assertSame(['v' => 1, 'steps' => 3, 'step_ms' => 100, 'fail_at_step' => 2], $job->payload);
    }

    /** @return array<string, array{0: array<string, mixed>}> */
    public static function invalidNoopInputs(): array
    {
        return [
            'too many steps' => [['steps' => 21, 'step_ms' => 0]],
            'zero steps' => [['steps' => 0, 'step_ms' => 0]],
            'slow step' => [['steps' => 1, 'step_ms' => 5001]],
            'fail after last step' => [['steps' => 2, 'step_ms' => 0, 'fail_at_step' => 3]],
            'text steps' => [['steps' => 'many', 'step_ms' => 0]],
        ];
    }

    #[DataProvider('invalidNoopInputs')]
    public function test_noop_input_is_bounded(array $input): void
    {
        $this->actingAs(User::factory()->create())->postJson('/dev/jobs', $input)->assertUnprocessable();
        $this->assertDatabaseCount('analysis_jobs', 0);
    }

    public function test_dev_routes_are_not_registered_in_production(): void
    {
        $app = $this->bootFreshAppIn('production');

        $this->assertFalse($app['router']->has('dev.jobs'));
        $this->assertFalse($app['router']->has('dev.jobs.store'));
        $this->assertTrue($app['router']->has('jobs.status'));
    }

    private function bootFreshAppIn(string $environment): mixed
    {
        $original = $_SERVER['APP_ENV'] ?? null;
        $_SERVER['APP_ENV'] = $_ENV['APP_ENV'] = $environment;

        try {
            $app = require base_path('bootstrap/app.php');
            $app->make(Kernel::class)->bootstrap();

            return $app;
        } finally {
            $_SERVER['APP_ENV'] = $_ENV['APP_ENV'] = $original;
        }
    }
}
