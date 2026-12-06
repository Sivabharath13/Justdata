<?php

declare(strict_types=1);

namespace App\Enums;

// data_quality_recommendations.status (M24). Only pending rows can be applied or dismissed.
enum RecommendationStatus: string
{
    case Pending = 'pending';
    case Applied = 'applied';
    case Dismissed = 'dismissed';
}
