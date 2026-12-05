<?php

declare(strict_types=1);

namespace App\Services;

use App\Enums\JobType;
use App\Models\AnalysisJob;
use App\Models\Dataset;
use App\Models\User;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Illuminate\Support\Facades\Storage;
use Illuminate\Support\Str;

class DatasetService
{
    public function __construct(private readonly JobService $jobs) {}

    /** Stores the file under a random name (private disk) and queues the ingest job. */
    public function upload(User $user, UploadedFile $file): Dataset
    {
        $extension = strtolower($file->getClientOriginalExtension());
        $path = $file->storeAs('uploads', Str::uuid()->toString().'.'.$extension, 'local');

        $dataset = new Dataset;
        $dataset->forceFill([
            'user_id' => $user->id,
            'name' => Str::limit($file->getClientOriginalName(), 180, ''),
            'source_type' => in_array($extension, ['xlsx', 'xls'], true) ? 'excel' : 'csv',
            'file_path' => $path,
            'status' => 'uploaded',
        ])->save();

        $this->jobs->create($user, JobType::Ingest, [], datasetId: $dataset->id);

        return $dataset;
    }

    public function ask(User $user, Dataset $dataset, string $question): AnalysisJob
    {
        return $this->jobs->create($user, JobType::Analyze, [
            'options' => ['require_approval' => false, 'language' => 'en'],
        ], datasetId: $dataset->id, question: $question);
    }

    /** @return list<array<string, mixed>> */
    public function preview(Dataset $dataset): array
    {
        if (! $dataset->isReady() || ! Schema::hasTable($dataset->dataTableName())) {
            return [];
        }

        return DB::table($dataset->dataTableName())
            ->limit(config('datasets.preview_rows'))
            ->get()
            ->map(fn ($row) => (array) $row)
            ->all();
    }

    public function delete(Dataset $dataset): void
    {
        Schema::dropIfExists($dataset->dataTableName());
        if ($dataset->file_path !== null) {
            Storage::disk('local')->delete($dataset->file_path);
        }
        $dataset->delete();
    }
}
