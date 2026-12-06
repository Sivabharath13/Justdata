<?php

declare(strict_types=1);

namespace Database\Factories;

use App\Enums\RecommendationStatus;
use App\Models\DataQualityRecommendation;
use App\Models\Dataset;
use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * @extends Factory<DataQualityRecommendation>
 */
class DataQualityRecommendationFactory extends Factory
{
    protected $model = DataQualityRecommendation::class;

    /** @return array<string, mixed> */
    public function definition(): array
    {
        return [
            'dataset_id' => Dataset::factory(),
            'check_key' => 'missing:age',
            'issue_type' => 'missing',
            'column_name' => 'age',
            'severity' => 'medium',
            'title' => 'Missing values in age',
            'explanation' => 'age is empty in 3 of 10 rows (30%).',
            'evidence' => ['count' => 3, 'pct' => 30.0, 'rows' => 10, 'estimated' => false],
            'options' => [
                ['key' => 'fill_median', 'label' => 'Fill with the median', 'action' => 'fill_missing', 'params' => ['strategy' => 'median']],
                ['key' => 'drop_rows', 'label' => 'Remove rows with a missing value', 'action' => 'drop_missing_rows', 'params' => []],
            ],
            'suggested_option' => 'fill_median',
            'worded_by' => 'rules',
            'status' => RecommendationStatus::Pending,
        ];
    }

    public function informationOnly(): static
    {
        return $this->state([
            'check_key' => 'pii:email', 'issue_type' => 'pii', 'column_name' => 'email',
            'options' => [], 'suggested_option' => null,
        ]);
    }
}
