<?php

declare(strict_types=1);

namespace App\Http\Controllers\Dev;

use App\Enums\JobType;
use App\Http\Controllers\Controller;
use App\Http\Requests\Dev\StartNoopJobRequest;
use App\Services\JobService;
use Illuminate\Http\JsonResponse;
use Illuminate\View\View;

// Local/testing only (routes/dev.php). Proves queued -> running -> done end-to-end.
class DevJobController extends Controller
{
    public function show(): View
    {
        return view('pages.dev.jobs');
    }

    public function store(StartNoopJobRequest $request, JobService $jobs): JsonResponse
    {
        $job = $jobs->create($request->user(), JobType::Noop, [
            'steps' => $request->integer('steps'),
            'step_ms' => $request->integer('step_ms'),
            'fail_at_step' => $request->filled('fail_at_step') ? $request->integer('fail_at_step') : null,
        ]);

        return response()->json(['id' => $job->id], 201);
    }
}
