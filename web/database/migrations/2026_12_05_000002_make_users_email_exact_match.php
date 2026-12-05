<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

// utf8mb4_unicode_ci treats 'àda@x' = 'ada@x', which let accented spellings reach a real account.
// Emails are lowercased before saving, so a binary collation is safe and exact.
return new class extends Migration
{
    public function up(): void
    {
        $this->setEmailCollation('utf8mb4_bin');
    }

    public function down(): void
    {
        $this->setEmailCollation('utf8mb4_unicode_ci');
    }

    private function setEmailCollation(string $collation): void
    {
        if (! in_array(Schema::getConnection()->getDriverName(), ['mysql', 'mariadb'], true)) {
            return; // SQLite (tests) already compares with BINARY by default.
        }

        Schema::table('users', function (Blueprint $table) use ($collation): void {
            $table->string('email')->collation($collation)->change();
        });
    }
};
