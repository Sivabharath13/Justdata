<?php

declare(strict_types=1);

namespace Tests\Feature;

use Illuminate\Support\Facades\Config;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

class HealthTest extends TestCase
{
    public function test_health_reports_ok_with_database_up(): void
    {
        $this->getJson('/health')
            ->assertOk()
            ->assertExactJson(['status' => 'ok', 'db' => true]);
    }

    public function test_health_still_answers_when_database_is_down(): void
    {
        Config::set('database.connections.sqlite.database', '/nonexistent/dir/db.sqlite');
        DB::purge('sqlite');

        $this->getJson('/health')
            ->assertOk()
            ->assertExactJson(['status' => 'ok', 'db' => false]);
    }

    public function test_home_page_loads(): void
    {
        $this->get('/')->assertOk();
    }
}
