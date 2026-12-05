<?php

declare(strict_types=1);

namespace Tests\Feature\Datasets;

use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\Dataset;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Storage;
use Tests\TestCase;

class DatasetTest extends TestCase
{
    use RefreshDatabase;

    protected function setUp(): void
    {
        parent::setUp();
        Storage::fake('local');
    }

    public function test_guest_is_redirected_to_login(): void
    {
        $this->get('/dashboard')->assertRedirect('/login');
        $this->post('/datasets')->assertRedirect('/login');
    }

    public function test_dashboard_lists_only_own_datasets(): void
    {
        $user = User::factory()->create();
        Dataset::factory()->for($user)->create(['name' => 'mine.csv']);
        Dataset::factory()->create(['name' => 'theirs.csv']);

        $this->actingAs($user)->get('/dashboard')
            ->assertOk()
            ->assertSee('mine.csv')
            ->assertDontSee('theirs.csv');
    }

    public function test_upload_stores_file_privately_and_queues_ingest(): void
    {
        $user = User::factory()->create();
        $file = UploadedFile::fake()->createWithContent('sales.csv', "region,revenue\nNorth,10\n");

        $response = $this->actingAs($user)->post('/datasets', ['file' => $file]);

        $dataset = Dataset::firstOrFail();
        $response->assertRedirect(route('datasets.show', $dataset));
        $this->assertSame('uploaded', $dataset->status);
        $this->assertStringStartsWith('uploads/', $dataset->file_path);
        $this->assertStringNotContainsString('sales', $dataset->file_path);
        Storage::disk('local')->assertExists($dataset->file_path);
        $this->assertSame(JobType::Ingest, AnalysisJob::firstOrFail()->type);
    }

    public function test_upload_rejects_other_file_types(): void
    {
        $user = User::factory()->create();
        $file = UploadedFile::fake()->createWithContent('run.php', '<?php echo 1;');

        $this->actingAs($user)->post('/datasets', ['file' => $file])->assertSessionHasErrors('file');
        $this->assertSame(0, Dataset::count());
    }

    public function test_upload_requires_a_file(): void
    {
        $this->actingAs(User::factory()->create())->post('/datasets', [])->assertSessionHasErrors('file');
    }

    public function test_owner_sees_dataset_page(): void
    {
        $dataset = Dataset::factory()->create(['name' => 'sales.csv']);

        $this->actingAs($dataset->user)->get(route('datasets.show', $dataset))->assertOk()->assertSee('sales.csv');
    }

    public function test_other_user_gets_404_for_dataset(): void
    {
        $dataset = Dataset::factory()->create();
        $other = User::factory()->create();

        $this->actingAs($other)->get(route('datasets.show', $dataset))->assertNotFound();
        $this->actingAs($other)->delete(route('datasets.destroy', $dataset))->assertNotFound();
        $this->assertModelExists($dataset);
    }

    public function test_owner_can_delete_dataset_and_its_file(): void
    {
        $dataset = Dataset::factory()->create();
        Storage::disk('local')->put($dataset->file_path, 'a,b');

        $this->actingAs($dataset->user)->delete(route('datasets.destroy', $dataset))
            ->assertRedirect(route('dashboard'));

        $this->assertModelMissing($dataset);
        Storage::disk('local')->assertMissing($dataset->file_path);
    }
}
