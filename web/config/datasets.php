<?php

declare(strict_types=1);

return [
    // Keep at or below PHP's upload_max_filesize / post_max_size (XAMPP default 40M).
    'max_upload_kb' => (int) env('DATASET_MAX_UPLOAD_KB', 40 * 1024),
    'preview_rows' => 20,
];
