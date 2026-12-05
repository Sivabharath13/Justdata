<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Http\Resources\JobStatusResource;
use App\Models\AnalysisJob;
use Illuminate\Support\Facades\Gate;

class JobStatusController extends Controller
{
    public function __invoke(AnalysisJob $job): JobStatusResource
    {
        Gate::authorize('view', $job);

        return new JobStatusResource($job);
    }
}
