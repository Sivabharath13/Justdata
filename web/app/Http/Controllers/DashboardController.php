<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Models\AnalysisJob;
use Illuminate\Http\Request;
use Illuminate\View\View;

class DashboardController extends Controller
{
    public function __invoke(Request $request): View
    {
        $user = $request->user();
        $datasets = $user->datasets()->latest()->get();
        $ready = $datasets->where('status', 'ready');

        return view('pages.dashboard', [
            'user' => $user,
            'datasets' => $datasets,
            'stats' => [
                'datasets' => $datasets->count(),
                'answered' => AnalysisJob::query()->where('user_id', $user->id)->where('type', 'analyze')->where('status', 'done')->count(),
                'rows' => (int) $ready->sum('row_count'),
                'health' => $ready->whereNotNull('health_score')->avg('health_score'),
            ],
            'analyses' => AnalysisJob::query()
                ->where('user_id', $user->id)
                ->where('type', 'analyze')
                ->with(['dataset:id,name', 'plan:id,job_id,chosen_method', 'report:id,job_id,summary'])
                ->latest('id')
                ->limit(15)
                ->get(),
            'maxUploadMb' => intdiv((int) config('datasets.max_upload_kb'), 1024),
        ]);
    }
}
