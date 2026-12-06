<?php

declare(strict_types=1);

namespace Tests\Feature\Auth;

use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

class RegisterTest extends TestCase
{
    use RefreshDatabase;

    private const STRONG_PASSWORD = 'Correct-Horse-42';

    /** @return array<string, string> */
    private function validInput(array $overrides = []): array
    {
        return array_merge([
            'name' => 'Ada Lovelace',
            'email' => 'ada@example.com',
            'password' => self::STRONG_PASSWORD,
            'password_confirmation' => self::STRONG_PASSWORD,
        ], $overrides);
    }

    public function test_register_page_renders_with_csrf_token(): void
    {
        $this->get('/register')
            ->assertOk()
            ->assertSee('name="_token"', false)
            ->assertSee('name="csrf-token"', false);
    }

    public function test_user_can_register_and_is_logged_in(): void
    {
        $this->post('/register', $this->validInput(['email' => '  Ada@Example.COM ']))
            ->assertRedirect(route('dashboard'));

        $user = User::sole();
        $this->assertAuthenticatedAs($user);
        $this->assertSame('ada@example.com', $user->email);
        $this->assertSame('free', $user->fresh()->plan);
        $this->assertTrue(Hash::check(self::STRONG_PASSWORD, $user->password));
    }

    public function test_register_cannot_set_plan_from_request(): void
    {
        $this->post('/register', $this->validInput(['plan' => 'enterprise']));

        $this->assertSame('free', User::sole()->fresh()->plan);
    }

    /** @return array<string, array{0: array<string, string>, 1: string}> */
    public static function invalidInputs(): array
    {
        return [
            'missing name' => [['name' => ''], 'name'],
            'missing email' => [['email' => ''], 'email'],
            'bad email' => [['email' => 'not-an-email'], 'email'],
            'short password' => [['password' => 'Ab1', 'password_confirmation' => 'Ab1'], 'password'],
            'no numbers' => [['password' => 'NoNumbersHere!', 'password_confirmation' => 'NoNumbersHere!'], 'password'],
            'no upper case' => [['password' => 'lowercase-only-42', 'password_confirmation' => 'lowercase-only-42'], 'password'],
            'mismatch' => [['password_confirmation' => 'Different-Pass-99'], 'password'],
        ];
    }

    #[DataProvider('invalidInputs')]
    public function test_register_rejects_invalid_input(array $overrides, string $field): void
    {
        $this->from('/register')
            ->post('/register', $this->validInput($overrides))
            ->assertRedirect('/register')
            ->assertSessionHasErrors($field);

        $this->assertGuest();
        $this->assertDatabaseCount('users', 0);
    }

    public function test_register_rejects_non_string_input_with_422(): void
    {
        $this->postJson('/register', $this->validInput(['email' => ['ada@example.com']]))
            ->assertStatus(422)
            ->assertJsonValidationErrors('email');
    }

    public function test_register_rejects_password_longer_than_bcrypt_limit(): void
    {
        $tooLong = 'Aa1'.str_repeat('x', 70); // 73 bytes

        $this->post('/register', $this->validInput(['password' => $tooLong, 'password_confirmation' => $tooLong]))
            ->assertSessionHasErrors('password');
        $this->assertDatabaseCount('users', 0);
    }

    public function test_register_stores_unicode_name_and_shows_it_escaped(): void
    {
        $this->post('/register', $this->validInput(['name' => 'Zoë 李 <b>']));

        $this->assertSame('Zoë 李 <b>', User::sole()->name);
        $this->get('/dashboard')->assertSee(', Zoë 李 &lt;b&gt;</h1>', false)->assertDontSee('<b></h1>', false);
    }

    public function test_register_rejects_duplicate_email_case_insensitively(): void
    {
        User::factory()->create(['email' => 'ada@example.com']);

        $this->post('/register', $this->validInput(['email' => 'ADA@example.com']))
            ->assertSessionHasErrors('email');

        $this->assertDatabaseCount('users', 1);
    }

    public function test_register_is_throttled_after_five_attempts_per_minute(): void
    {
        for ($attempt = 1; $attempt <= 5; $attempt++) {
            $this->post('/register', $this->validInput(['email' => '']))->assertStatus(302);
        }

        $this->post('/register', $this->validInput())->assertStatus(429);
        $this->assertDatabaseCount('users', 0);
    }

    public function test_logged_in_user_is_redirected_away_from_register(): void
    {
        $this->actingAs(User::factory()->create())
            ->get('/register')
            ->assertRedirect(route('dashboard'));
    }
}
