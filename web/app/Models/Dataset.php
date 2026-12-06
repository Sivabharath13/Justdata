<?php

declare(strict_types=1);

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Hidden;
use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Illuminate\Database\Eloquent\Relations\HasOne;

#[Hidden(['file_path'])]
class Dataset extends Model
{
    use HasFactory;

    // Set explicitly by UploadService and the engine; never from request input.
    protected $guarded = ['*'];

    protected function casts(): array
    {
        return [
            'row_count' => 'integer',
            'col_count' => 'integer',
            'health_score' => 'integer',
            'health_issues' => 'array',
        ];
    }

    // Built from the integer id only, never from user text (security rule).
    public function dataTableName(): string
    {
        return 'ds_'.(int) $this->getKey();
    }

    public function isReady(): bool
    {
        return $this->status === 'ready';
    }

    /** @return BelongsTo<User, $this> */
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    /** @return HasMany<DatasetColumn, $this> */
    public function columns(): HasMany
    {
        return $this->hasMany(DatasetColumn::class)->orderBy('position');
    }

    /** @return HasMany<AnalysisJob, $this> */
    public function jobs(): HasMany
    {
        return $this->hasMany(AnalysisJob::class);
    }

    /** @return HasMany<DataQualityRecommendation, $this> */
    public function recommendations(): HasMany
    {
        return $this->hasMany(DataQualityRecommendation::class);
    }

    /** @return HasOne<AnalysisJob, $this> */
    public function latestQualityJob(): HasOne
    {
        return $this->hasOne(AnalysisJob::class)->where('type', 'quality')->latestOfMany();
    }

    /** @return HasOne<AnalysisJob, $this> */
    public function latestIngestJob(): HasOne
    {
        return $this->hasOne(AnalysisJob::class)->where('type', 'ingest')->latestOfMany();
    }
}
