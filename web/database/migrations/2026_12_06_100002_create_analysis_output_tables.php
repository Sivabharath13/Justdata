<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

// docs/schema.sql: everything one analysis job produces. Written by the engine only.
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('analysis_plans', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('job_id')->constrained('analysis_jobs')->cascadeOnDelete();
            $table->string('goal', 40);
            $table->string('target_column', 190)->nullable();
            $table->json('params')->nullable();
            $table->string('user_method', 60)->nullable();
            $table->string('chosen_method', 60);
            $table->enum('verdict', ['suitable', 'caveats', 'not_suitable'])->nullable();
            $table->text('reason');
            $table->json('steps');
            $table->timestamp('approved_at')->nullable();
            $table->timestamps();
        });

        Schema::create('cleaning_logs', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('job_id')->constrained('analysis_jobs')->cascadeOnDelete();
            $table->unsignedInteger('step_no');
            $table->string('action', 60);
            $table->string('column_name', 190)->nullable();
            $table->unsignedInteger('rows_affected')->default(0);
            $table->text('detail')->nullable();
            $table->timestamps();
        });

        Schema::create('analysis_results', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('job_id')->constrained('analysis_jobs')->cascadeOnDelete();
            $table->string('method', 60);
            $table->json('tables')->nullable();
            $table->json('metrics')->nullable();
            $table->json('assumptions')->nullable();
            $table->json('warnings')->nullable();
            $table->text('code')->nullable();
            $table->timestamps();
        });

        Schema::create('charts', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('job_id')->constrained('analysis_jobs')->cascadeOnDelete();
            $table->string('chart_type', 30);
            $table->string('title', 190);
            $table->json('spec');
            $table->unsignedInteger('position')->default(0);
            $table->timestamps();
        });

        Schema::create('reports', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('job_id')->constrained('analysis_jobs')->cascadeOnDelete();
            $table->text('summary');
            $table->json('body');
            $table->json('caveats')->nullable();
            $table->json('follow_ups')->nullable();
            $table->boolean('grounding_passed')->default(false);
            $table->string('pdf_path', 255)->nullable();
            $table->string('xlsx_path', 255)->nullable();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        foreach (['reports', 'charts', 'analysis_results', 'cleaning_logs', 'analysis_plans'] as $table) {
            Schema::dropIfExists($table);
        }
    }
};
