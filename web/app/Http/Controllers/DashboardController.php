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

        return view('pages.dashboard', [
            'user' => $user,
            'datasets' => $user->datasets()->latest()->get(),
            'analyses' => AnalysisJob::query()
                ->where('user_id', $user->id)
                ->where('type', 'analyze')
                ->with('dataset:id,name')
                ->latest('id')
                ->limit(15)
                ->get(),
            'maxUploadMb' => intdiv((int) config('datasets.max_upload_kb'), 1024),
        ]);
    }
}
