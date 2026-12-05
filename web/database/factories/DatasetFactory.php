<?php

declare(strict_types=1);

namespace Database\Factories;

use App\Models\Dataset;
use App\Models\User;
use Illuminate\Database\Eloquent\Factories\Factory;

/**
 * @extends Factory<Dataset>
 */
class DatasetFactory extends Factory
{
    protected $model = Dataset::class;

    /** @return array<string, mixed> */
    public function definition(): array
    {
        return [
            'user_id' => User::factory(),
            'name' => 'sales.csv',
            'source_type' => 'csv',
            'file_path' => 'uploads/'.fake()->uuid().'.csv',
            'status' => 'ready',
            'row_count' => 10,
            'col_count' => 3,
        ];
    }
}
