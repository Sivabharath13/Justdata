<?php

declare(strict_types=1);

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;

class UploadDatasetRequest extends FormRequest
{
    /** @return array<string, mixed> */
    public function rules(): array
    {
        return [
            // extensions: checks the client name; mimetypes: checks the sniffed content type.
            'file' => [
                'required', 'file',
                'extensions:csv,txt,xlsx,xls',
                'mimetypes:text/plain,text/csv,application/csv,text/x-csv,application/vnd.ms-excel,'
                    .'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/octet-stream,application/zip',
                'max:'.config('datasets.max_upload_kb'),
            ],
        ];
    }

    /** @return array<string, string> */
    public function messages(): array
    {
        return [
            'file.extensions' => 'Upload a CSV or Excel file (.csv, .xlsx, .xls).',
            'file.mimetypes' => 'This file does not look like a CSV or Excel file.',
            'file.max' => 'The file is larger than the upload limit.',
        ];
    }
}
