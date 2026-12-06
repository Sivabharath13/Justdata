<?php

declare(strict_types=1);

namespace Tests\Feature\Auth;

use App\Models\User;
use Illuminate\Contracts\Encryption\Encrypter;
use Illuminate\Foundation\Http\Middleware\PreventRequestForgery;
use Illuminate\Foundation\Testing\RefreshDatabase;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

class SessionTest extends TestCase
{
    use RefreshDatabase;

    public function test_guest_is_redirected_to_login(): void
    {
        $this->get('/dashboard')->assertRedirect(route('login'));
        $this->get('/')->assertRedirect(route('login'));
    }

    public function test_logged_in_user_sees_dashboard(): void
    {
        $this->actingAs(User::factory()->create(['name' => 'Ada']))
            ->get('/dashboard')
            ->assertOk()
            ->assertSee(', Ada</h1>', false);
    }

    public function test_home_redirects_logged_in_user_to_dashboard(): void
    {
        $this->actingAs(User::factory()->create())->get('/')->assertRedirect('/dashboard');
    }

    public function test_dashboard_escapes_user_name(): void
    {
        $payload = '<script>alert(1)</script>';

        $this->actingAs(User::factory()->create(['name' => $payload]))
            ->get('/dashboard')
            ->assertDontSee($payload, false)
            ->assertSee(e($payload), false);
    }

    public function test_logout_ends_the_session(): void
    {
        $this->actingAs(User::factory()->create())
            ->post('/logout')
            ->assertRedirect(route('login'));

        $this->assertGuest();
        $this->get('/dashboard')->assertRedirect(route('login'));
    }

    public function test_pages_send_security_headers(): void
    {
        $this->get('/login')
            ->assertHeader('X-Frame-Options', 'DENY')
            ->assertHeader('X-Content-Type-Options', 'nosniff')
            ->assertHeader('Referrer-Policy', 'same-origin')
            ->assertHeader('Content-Security-Policy');
    }

    public function test_logout_requires_post(): void
    {
        $this->actingAs(User::factory()->create())->get('/logout')->assertStatus(405);
    }

    /** @return array<string, array{0: string}> */
    public static function protectedPosts(): array
    {
        return ['login' => ['/login'], 'register' => ['/register'], 'logout' => ['/logout']];
    }

    #[DataProvider('protectedPosts')]
    public function test_cross_site_posts_with_forged_token_are_rejected(string $path): void
    {
        $this->enforceCsrfInTests();

        $this->withHeader('Sec-Fetch-Site', 'cross-site')
            ->post($path, ['_token' => 'forged'])
            ->assertStatus(419);
    }

    // Laravel skips CSRF checks while running tests; turn them back on for this test only.
    private function enforceCsrfInTests(): void
    {
        $this->app->instance(PreventRequestForgery::class, new class($this->app, $this->app->make(Encrypter::class)) extends PreventRequestForgery
        {
            protected function runningUnitTests(): bool
            {
                return false;
            }
        });
    }
}
