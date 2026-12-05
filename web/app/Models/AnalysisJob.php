<?php

declare(strict_types=1);

namespace App\Models;

use App\Enums\JobStatus;
use App\Enums\JobType;
use Database\Factories\AnalysisJobFactory;
use Illuminate\Database\Eloquent\Attributes\Hidden;
use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Illuminate\Database\Eloquent\Relations\HasOne;

/**
 * Rows are created only by JobService; the engine owns every column after insert (ADR 001 §5).
 */
#[Hidden(['payload', 'locked_by', 'locked_at', 'attempts'])]
class AnalysisJob extends Model
{
    /** @use HasFactory<AnalysisJobFactory> */
    use HasFactory;

    // Nothing is mass-assignable: JobService sets each insert column explicitly.
    protected $guarded = ['*'];

    protected function casts(): array
    {
        return [
            'type' => JobType::class,
            'status' => JobStatus::class,
            'payload' => 'array',
            'progress' => 'integer',
            'attempts' => 'integer',
            'locked_at' => 'datetime',
            'started_at' => 'datetime',
            'finished_at' => 'datetime',
        ];
    }

    /** @return BelongsTo<User, $this> */
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    /** @return BelongsTo<Dataset, $this> */
    public function dataset(): BelongsTo
    {
        return $this->belongsTo(Dataset::class);
    }

    /** @return HasOne<AnalysisPlan, $this> */
    public function plan(): HasOne
    {
        return $this->hasOne(AnalysisPlan::class, 'job_id');
    }

    /** @return HasOne<AnalysisResult, $this> */
    public function result(): HasOne
    {
        return $this->hasOne(AnalysisResult::class, 'job_id');
    }

    /** @return HasOne<Report, $this> */
    public function report(): HasOne
    {
        return $this->hasOne(Report::class, 'job_id');
    }

    /** @return HasMany<Chart, $this> */
    public function charts(): HasMany
    {
        return $this->hasMany(Chart::class, 'job_id')->orderBy('position');
    }

    /** @return HasMany<CleaningLog, $this> */
    public function cleaningLogs(): HasMany
    {
        return $this->hasMany(CleaningLog::class, 'job_id')->orderBy('step_no');
    }
}
