<?php

declare(strict_types=1);

namespace Tests\Feature\Auth;

use App\Http\Requests\LoginRequest;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class LoginTest extends TestCase
{
    use RefreshDatabase;

    private function failLogin(string $email): void
    {
        $this->post('/login', ['email' => $email, 'password' => 'Wrong-Password-1']);
    }

    public function test_login_page_renders_with_csrf_token(): void
    {
        $this->get('/login')->assertOk()->assertSee('name="_token"', false);
    }

    public function test_user_can_log_in(): void
    {
        $user = User::factory()->create(['email' => 'ada@example.com']);

        $this->post('/login', ['email' => 'Ada@Example.com', 'password' => 'password'])
            ->assertRedirect(route('dashboard'));

        $this->assertAuthenticatedAs($user);
    }

    public function test_login_regenerates_the_session_id(): void
    {
        User::factory()->create(['email' => 'ada@example.com']);
        $this->startSession();
        $idBefore = session()->getId();

        $this->post('/login', ['email' => 'ada@example.com', 'password' => 'password']);

        $this->assertNotSame($idBefore, session()->getId());
    }

    public function test_wrong_password_and_unknown_email_give_the_same_message(): void
    {
        User::factory()->create(['email' => 'ada@example.com']);

        $this->post('/login', ['email' => 'ada@example.com', 'password' => 'nope'])
            ->assertSessionHasErrors(['email' => __('auth.failed')]);
        $this->post('/login', ['email' => 'ghost@example.com', 'password' => 'nope'])
            ->assertSessionHasErrors(['email' => __('auth.failed')]);

        $this->assertGuest();
    }

    private function lockOut(string $email): void
    {
        $this->freezeTime();
        for ($attempt = 1; $attempt <= LoginRequest::MAX_ATTEMPTS; $attempt++) {
            $this->failLogin($email);
        }
    }

    private function lockoutMessage(): string
    {
        return __('auth.throttle', ['seconds' => 60]);
    }

    public function test_login_locks_out_after_five_failures(): void
    {
        User::factory()->create(['email' => 'ada@example.com']);
        $this->lockOut('ada@example.com');

        // Even the correct password is refused while locked out.
        $this->post('/login', ['email' => 'ada@example.com', 'password' => 'password'])
            ->assertSessionHasErrors(['email' => $this->lockoutMessage()]);
        $this->assertGuest();
    }

    public function test_lockout_is_per_email(): void
    {
        $other = User::factory()->create(['email' => 'grace@example.com']);
        $this->lockOut('ada@example.com');

        $this->post('/login', ['email' => 'grace@example.com', 'password' => 'password'])
            ->assertRedirect(route('dashboard'));
        $this->assertAuthenticatedAs($other);
    }

    public function test_accented_spellings_share_the_lockout(): void
    {
        User::factory()->create(['email' => 'ada@example.com']);
        $this->lockOut('ada@example.com');

        $this->post('/login', ['email' => 'àdá@exámple.com', 'password' => 'Wrong-Password-1'])
            ->assertSessionHasErrors(['email' => $this->lockoutMessage()]);
    }

    public function test_login_rejects_non_string_email_with_422(): void
    {
        $this->postJson('/login', ['email' => ['ada@example.com'], 'password' => 'x'])
            ->assertStatus(422)
            ->assertJsonValidationErrors('email');
    }

    public function test_login_validates_input(): void
    {
        $this->post('/login', ['email' => 'not-an-email', 'password' => ''])
            ->assertSessionHasErrors(['email', 'password']);
    }
}
