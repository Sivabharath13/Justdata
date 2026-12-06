<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Http\Requests\UpdateLlmSettingsRequest;
use App\Services\LlmSettingsService;
use Illuminate\Http\RedirectResponse;
use Illuminate\Http\Request;
use Illuminate\View\View;

class SettingsController extends Controller
{
    public function __construct(private readonly LlmSettingsService $settings) {}

    public function show(Request $request): View
    {
        return view('pages.settings', [
            'setting' => $this->settings->forUser($request->user()),
            'providers' => config('llm.providers'),
            'encryptionReady' => $this->settings->isConfigured(),
        ]);
    }

    public function update(UpdateLlmSettingsRequest $request): RedirectResponse
    {
        if (! $this->settings->isConfigured() && $request->filled('api_key')) {
            return back()->withErrors(['api_key' => 'Key storage is not set up on the server (LLM_SETTINGS_KEY).']);
        }
        $this->settings->save($request->user(), [
            ...$request->safe()->except(['enabled', 'remove_key']),
            'enabled' => $request->boolean('enabled'),
            'remove_key' => $request->boolean('remove_key'),
        ]);

        return redirect()->route('settings')->with('status', 'Settings saved. New questions will use this model.');
    }
}
