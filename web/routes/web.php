<?php

declare(strict_types=1);

use App\Http\Controllers\AnalysisController;
use App\Http\Controllers\Auth\LoginController;
use App\Http\Controllers\Auth\RegisterController;
use App\Http\Controllers\DashboardController;
use App\Http\Controllers\DataQualityController;
use App\Http\Controllers\DatasetController;
use App\Http\Controllers\HealthController;
use App\Http\Controllers\JobStatusController;
use App\Http\Controllers\SettingsController;
use Illuminate\Support\Facades\Route;

Route::get('/health', HealthController::class)->name('health');

Route::middleware('guest')->group(function (): void {
    Route::get('/register', [RegisterController::class, 'create'])->name('register');
    Route::post('/register', [RegisterController::class, 'store'])->middleware('throttle:register');
    Route::get('/login', [LoginController::class, 'create'])->name('login');
    Route::post('/login', [LoginController::class, 'store'])->middleware('throttle:login');
});

// Everything below requires a logged-in user; add new app routes inside this group.
Route::middleware('auth')->group(function (): void {
    Route::redirect('/', '/dashboard');
    Route::get('/dashboard', DashboardController::class)->name('dashboard');
    Route::post('/logout', [LoginController::class, 'destroy'])->name('logout');

    Route::get('/settings', [SettingsController::class, 'show'])->name('settings');
    Route::put('/settings', [SettingsController::class, 'update'])->middleware('throttle:20,1')->name('settings.update');

    Route::get('/api/jobs/{job}', JobStatusController::class)
        ->whereNumber('job')
        ->middleware('throttle:120,1')
        ->name('jobs.status');

    Route::post('/datasets', [DatasetController::class, 'store'])->middleware('throttle:20,1')->name('datasets.store');
    Route::get('/datasets/{dataset}', [DatasetController::class, 'show'])->whereNumber('dataset')->name('datasets.show');
    Route::delete('/datasets/{dataset}', [DatasetController::class, 'destroy'])->whereNumber('dataset')->name('datasets.destroy');

    // M24 data quality recommendations. scopeBindings(): a recommendation must belong to the dataset.
    Route::get('/api/datasets/{dataset}/recommendations', [DataQualityController::class, 'index'])
        ->whereNumber('dataset')->middleware('throttle:60,1')->name('recommendations.index');
    Route::patch('/api/datasets/{dataset}/recommendations/{recommendation}', [DataQualityController::class, 'update'])
        ->whereNumber(['dataset', 'recommendation'])->scopeBindings()->middleware('throttle:60,1')->name('recommendations.update');
    Route::post('/api/datasets/{dataset}/quality-checks', [DataQualityController::class, 'recheck'])
        ->whereNumber('dataset')->middleware('throttle:10,1')->name('recommendations.recheck');

    Route::post('/datasets/{dataset}/analyses', [AnalysisController::class, 'store'])
        ->whereNumber('dataset')->middleware('throttle:30,1')->name('analyses.store');
    Route::get('/analyses/{job}', [AnalysisController::class, 'show'])->whereNumber('job')->name('analyses.show');
    Route::get('/api/analyses/{job}/result', [AnalysisController::class, 'result'])
        ->whereNumber('job')->middleware('throttle:60,1')->name('analyses.result');
});
