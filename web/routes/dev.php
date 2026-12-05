<?php

declare(strict_types=1);

use App\Http\Controllers\Dev\DevJobController;
use Illuminate\Support\Facades\Route;

// Loaded by bootstrap/app.php only when APP_ENV is local or testing (ADR 001 §10).
Route::middleware(['web', 'auth'])->prefix('dev')->name('dev.')->group(function (): void {
    Route::get('/jobs', [DevJobController::class, 'show'])->name('jobs');
    Route::post('/jobs', [DevJobController::class, 'store'])->middleware('throttle:30,1')->name('jobs.store');
});
