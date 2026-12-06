<?php

declare(strict_types=1);

namespace App\Providers;

use App\Services\LlmSettingsService;
use Illuminate\Cache\RateLimiting\Limit;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\Facades\View;
use Illuminate\Support\ServiceProvider;
use Illuminate\Validation\Rules\Password;

class AppServiceProvider extends ServiceProvider
{
    public function boot(): void
    {
        $this->configurePasswordRules();
        $this->configureRateLimits();
        $this->shareShellData();
    }

    /** Sidebar data for the app layout: recent datasets and which engine answers questions. */
    private function shareShellData(): void
    {
        View::composer('layouts.app', function ($view): void {
            $user = auth()->user();
            if ($user === null) {
                return;
            }
            $setting = app(LlmSettingsService::class)->forUser($user);
            $view->with([
                'navDatasets' => $user->datasets()->latest()->limit(8)->get(['id', 'name', 'status']),
                'aiReady' => $setting !== null ? ($setting->enabled && $setting->hasKey()) : filled(config('llm.server_default')),
                'aiModel' => $setting?->model,
            ]);
        });
    }

    private function configurePasswordRules(): void
    {
        Password::defaults(function (): Password {
            $rule = Password::min(12)->mixedCase()->numbers();

            // The breach check calls an external API, so tests and local dev stay offline.
            return $this->app->isProduction() ? $rule->uncompromised() : $rule;
        });
    }

    private function configureRateLimits(): void
    {
        RateLimiter::for('register', fn (Request $request) => Limit::perMinute(5)->by($request->ip()));

        // IP-wide backstop; the per-email+IP lockout lives in LoginRequest.
        RateLimiter::for('login', fn (Request $request) => Limit::perMinute(20)->by($request->ip()));
    }
}
