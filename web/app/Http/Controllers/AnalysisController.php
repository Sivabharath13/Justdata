<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Http\Requests\AskQuestionRequest;
use App\Http\Resources\AnalysisResultResource;
use App\Models\AnalysisJob;
use App\Models\Dataset;
use App\Services\DatasetService;
use Illuminate\Http\RedirectResponse;
use Illuminate\Support\Facades\Gate;
use Illuminate\View\View;

class AnalysisController extends Controller
{
    public function store(AskQuestionRequest $request, Dataset $dataset, DatasetService $datasets): RedirectResponse
    {
        Gate::authorize('view', $dataset);
        if (! $dataset->isReady()) {
            return back()->withErrors(['question' => 'This dataset is not ready yet.']);
        }

        $job = $datasets->ask($request->user(), $dataset, $request->string('question')->trim()->toString());

        return redirect()->route('analyses.show', $job);
    }

    public function show(AnalysisJob $job): View
    {
        Gate::authorize('view', $job);
        abort_unless($job->type->value === 'analyze', 404);
        $job->load('dataset:id,name');

        return view('pages.analyses.show', ['job' => $job]);
    }

    public function result(AnalysisJob $job): AnalysisResultResource
    {
        Gate::authorize('view', $job);
        abort_unless($job->type->value === 'analyze', 404);
        $job->load(['dataset:id,name', 'plan', 'result', 'report', 'charts', 'cleaningLogs']);

        return new AnalysisResultResource($job);
    }
}
