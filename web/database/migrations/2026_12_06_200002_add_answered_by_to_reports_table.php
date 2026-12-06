<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        // "AI analyst · <model>" or "Built-in rules (...)": shown on the report so users know who answered.
        Schema::table('reports', function (Blueprint $table): void {
            $table->string('answered_by', 140)->nullable()->after('grounding_passed');
        });
    }

    public function down(): void
    {
        Schema::table('reports', function (Blueprint $table): void {
            $table->dropColumn('answered_by');
        });
    }
};
