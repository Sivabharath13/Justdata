<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Enums\RecommendationStatus;
use App\Http\Requests\UploadDatasetRequest;
use App\Models\DataQualityRecommendation;
use App\Models\Dataset;
use App\Services\DatasetService;
use Illuminate\Http\RedirectResponse;
use Illuminate\Support\Facades\Gate;
use Illuminate\View\View;

class DatasetController extends Controller
{
    public function __construct(private readonly DatasetService $datasets) {}

    public function store(UploadDatasetRequest $request): RedirectResponse
    {
        $dataset = $this->datasets->upload($request->user(), $request->file('file'));

        return redirect()->route('datasets.show', $dataset);
    }

    public function show(Dataset $dataset): View
    {
        Gate::authorize('view', $dataset);
        $dataset->load(['columns', 'latestIngestJob', 'latestQualityJob', 'recommendations']);

        return view('pages.datasets.show', [
            'dataset' => $dataset,
            'preview' => $this->datasets->preview($dataset),
            'recommendations' => $dataset->recommendations->sortBy(fn (DataQualityRecommendation $rec) => [
                $rec->status === RecommendationStatus::Pending ? 0 : 1,
                DataQualityRecommendation::SEVERITY_ORDER[$rec->severity] ?? 9,
                $rec->id,
            ])->values(),
            'analyses' => $dataset->jobs()->where('type', 'analyze')->latest('id')->limit(10)->get(),
        ]);
    }

    public function destroy(Dataset $dataset): RedirectResponse
    {
        Gate::authorize('delete', $dataset);
        $this->datasets->delete($dataset);

        return redirect()->route('dashboard')->with('status', 'Dataset deleted.');
    }
}
