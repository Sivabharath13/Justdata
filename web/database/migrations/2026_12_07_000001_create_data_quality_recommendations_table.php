<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

// M24: written by the engine (ingest/quality jobs); PHP only records the user's decision.
// Approved rows are replayed on the in-memory working copy; ds_{id} is never changed.
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('data_quality_recommendations', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('dataset_id')->constrained()->cascadeOnDelete();
            $table->string('check_key', 220);
            $table->string('issue_type', 30);
            $table->string('column_name', 190)->nullable();
            $table->enum('severity', ['high', 'medium', 'low']);
            $table->string('title', 190);
            $table->text('explanation');
            $table->json('evidence');
            $table->json('options');
            $table->string('suggested_option', 40)->nullable();
            $table->string('chosen_option', 40)->nullable();
            $table->string('worded_by', 20)->default('rules');
            $table->enum('status', ['pending', 'applied', 'dismissed'])->default('pending');
            $table->timestamp('decided_at')->nullable();
            $table->foreignId('decided_by')->nullable()->constrained('users')->nullOnDelete();
            $table->timestamps();
            $table->unique(['dataset_id', 'check_key']);
            $table->index(['dataset_id', 'status']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('data_quality_recommendations');
    }
};
