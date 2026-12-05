<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

// Contract: docs/api-contract.md + ADR 001. Mirrored by engine/tests/conftest.py DDL.
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('analysis_jobs', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->unsignedBigInteger('dataset_id')->nullable(); // FK to datasets added in M04
            $table->string('type', 20);
            $table->text('question')->nullable();
            $table->json('payload')->nullable();
            $table->enum('status', ['queued', 'running', 'awaiting_approval', 'done', 'failed', 'cancelled'])
                ->default('queued');
            $table->unsignedTinyInteger('progress')->default(0);
            $table->string('current_step', 60)->nullable();
            $table->unsignedTinyInteger('attempts')->default(0);
            $table->string('locked_by', 60)->nullable();
            $table->timestamp('locked_at')->nullable();
            $table->timestamp('started_at')->nullable();
            $table->timestamp('finished_at')->nullable();
            $table->string('error_code', 40)->nullable();
            $table->string('error', 500)->nullable();
            $table->timestamps();

            $table->index(['status', 'locked_at']);
            $table->index(['user_id', 'id']);
            $table->index('dataset_id');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('analysis_jobs');
    }
};
