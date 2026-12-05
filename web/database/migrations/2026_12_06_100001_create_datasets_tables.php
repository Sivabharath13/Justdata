<?php

declare(strict_types=1);

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

// docs/schema.sql: datasets + dataset_columns. Uploaded rows live in ds_{id}, created by the engine.
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('datasets', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('name', 190);
            $table->enum('source_type', ['csv', 'excel', 'mysql']);
            $table->string('file_path', 255)->nullable();
            $table->string('sheet_name', 120)->nullable();
            $table->string('table_name', 64)->nullable();
            $table->unsignedInteger('row_count')->default(0);
            $table->unsignedInteger('col_count')->default(0);
            $table->enum('status', ['uploaded', 'ingesting', 'ready', 'failed'])->default('uploaded')->index();
            $table->unsignedTinyInteger('health_score')->nullable();
            $table->json('health_issues')->nullable();
            $table->text('error')->nullable();
            $table->timestamps();
        });

        Schema::create('dataset_columns', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('dataset_id')->constrained()->cascadeOnDelete();
            $table->unsignedInteger('position');
            $table->string('name', 190);
            $table->string('original_name', 190);
            $table->string('dtype', 30);
            $table->string('semantic_type', 30)->nullable();
            $table->decimal('missing_pct', 5, 2)->default(0);
            $table->unsignedInteger('n_unique')->default(0);
            $table->json('stats')->nullable();
            $table->json('issues')->nullable();
            $table->timestamps();
        });

        Schema::table('analysis_jobs', function (Blueprint $table): void {
            $table->foreign('dataset_id')->references('id')->on('datasets')->cascadeOnDelete();
        });
    }

    public function down(): void
    {
        Schema::table('analysis_jobs', function (Blueprint $table): void {
            $table->dropForeign(['dataset_id']);
        });
        Schema::dropIfExists('dataset_columns');
        Schema::dropIfExists('datasets');
    }
};
