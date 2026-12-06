<?php

declare(strict_types=1);

namespace Tests\Feature;

use App\Models\User;
use App\Models\UserLlmSetting;
use App\Services\LlmSettingsService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class SettingsTest extends TestCase
{
    use RefreshDatabase;

    private const KEY = 'sk-or-v1-abcdefghijklmnop1234';

    protected function setUp(): void
    {
        parent::setUp();
        config(['llm.settings_key' => base64_encode(str_repeat('t', 32))]);
    }

    /** @return array<string, mixed> */
    private function form(array $overrides = []): array
    {
        return [
            'provider' => 'openrouter', 'model' => 'google/gemini-2.5-flash',
            'api_key' => self::KEY, 'enabled' => '1', ...$overrides,
        ];
    }

    public function test_guest_is_redirected(): void
    {
        $this->get('/settings')->assertRedirect('/login');
        $this->put('/settings', $this->form())->assertRedirect('/login');
    }

    public function test_page_shows_rules_mode_by_default(): void
    {
        $this->actingAs(User::factory()->create())->get('/settings')
            ->assertOk()->assertSee('Using the built-in rules')->assertSee('OpenRouter');
    }

    public function test_saves_key_encrypted_and_shows_only_last_four(): void
    {
        $user = User::factory()->create();

        $this->actingAs($user)->put('/settings', $this->form())->assertRedirect('/settings');

        $setting = UserLlmSetting::where('user_id', $user->id)->firstOrFail();
        $this->assertStringStartsWith('v1:', $setting->api_key_encrypted);
        $this->assertStringNotContainsString(self::KEY, $setting->api_key_encrypted);
        $this->assertSame('1234', $setting->key_hint);
        $this->assertSame(self::KEY, app(LlmSettingsService::class)->decrypt($setting->api_key_encrypted, $user->id));
        $this->assertNull(app(LlmSettingsService::class)->decrypt($setting->api_key_encrypted, $user->id + 1));
        $this->assertArrayNotHasKey('api_key_encrypted', $setting->toArray());

        $this->actingAs($user)->get('/settings')
            ->assertSee('AI analyst is on')->assertSee('1234')->assertDontSee(self::KEY);
    }

    public function test_empty_key_keeps_the_saved_one_and_remove_clears_it(): void
    {
        $user = User::factory()->create();
        $this->actingAs($user)->put('/settings', $this->form());
        $before = UserLlmSetting::where('user_id', $user->id)->value('api_key_encrypted');

        $this->actingAs($user)->put('/settings', $this->form(['api_key' => '', 'model' => 'google/gemini-2.5-pro']));
        $this->assertSame($before, UserLlmSetting::where('user_id', $user->id)->value('api_key_encrypted'));

        $this->actingAs($user)->put('/settings', $this->form(['api_key' => '', 'remove_key' => '1']));
        $setting = UserLlmSetting::where('user_id', $user->id)->firstOrFail();
        $this->assertNull($setting->api_key_encrypted);
        $this->assertNull($setting->key_hint);
    }

    public function test_validation_rejects_bad_input(): void
    {
        $user = User::factory()->create();

        $this->actingAs($user)->put('/settings', $this->form(['provider' => 'evil']))->assertSessionHasErrors('provider');
        $this->actingAs($user)->put('/settings', $this->form(['model' => 'bad model; drop']))->assertSessionHasErrors('model');
        $this->actingAs($user)->put('/settings', $this->form(['api_key' => 'has space key']))->assertSessionHasErrors('api_key');
        $this->actingAs($user)->put('/settings', $this->form(['provider' => 'custom', 'base_url' => 'http://insecure.example']))
            ->assertSessionHasErrors('base_url');
        $this->assertSame(0, UserLlmSetting::count());
    }

    public function test_settings_are_per_user(): void
    {
        $owner = User::factory()->create();
        $this->actingAs($owner)->put('/settings', $this->form());

        $this->actingAs(User::factory()->create())->get('/settings')
            ->assertSee('Using the built-in rules')->assertDontSee('1234');
    }
}
