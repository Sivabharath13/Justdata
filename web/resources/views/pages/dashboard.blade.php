@extends('layouts.app')

@section('title', 'Dashboard')

@section('content')
    <h1>Hello, {{ $user->name }}</h1>

    @if (session('status'))
        <p class="notice">{{ session('status') }}</p>
    @endif

    <section class="card">
        <h2>Upload data</h2>
        <p class="muted">CSV or Excel (.csv, .xlsx, .xls), up to {{ $maxUploadMb }} MB. Your file stays private to your account.</p>
        <form method="POST" action="{{ route('datasets.store') }}" enctype="multipart/form-data" class="form form-row">
            @csrf
            <input type="file" name="file" accept=".csv,.txt,.xlsx,.xls" required>
            <button type="submit" class="button">Upload</button>
        </form>
        @error('file') <p class="field-error">{{ $message }}</p> @enderror
    </section>

    <section class="card">
        <h2>Your datasets</h2>
        @if ($datasets->isEmpty())
            <p class="muted empty-state">No datasets yet. Upload a file to get started.</p>
        @else
            <table class="data-table">
                <thead><tr><th>Name</th><th>Status</th><th class="num">Rows</th><th class="num">Columns</th><th class="num">Health</th><th>Uploaded</th></tr></thead>
                <tbody>
                @foreach ($datasets as $dataset)
                    <tr>
                        <td><a href="{{ route('datasets.show', $dataset) }}">{{ $dataset->name }}</a></td>
                        <td><span class="status status-{{ $dataset->status }}">{{ $dataset->status }}</span></td>
                        <td class="num">{{ number_format($dataset->row_count) }}</td>
                        <td class="num">{{ $dataset->col_count }}</td>
                        <td class="num">{{ $dataset->health_score ?? '–' }}</td>
                        <td>{{ $dataset->created_at->diffForHumans() }}</td>
                    </tr>
                @endforeach
                </tbody>
            </table>
        @endif
    </section>

    @if ($analyses->isNotEmpty())
        <section class="card">
            <h2>Recent questions</h2>
            <ul class="plain-list">
                @foreach ($analyses as $analysis)
                    <li>
                        <a href="{{ route('analyses.show', $analysis) }}">{{ \Illuminate\Support\Str::limit($analysis->question, 110) }}</a>
                        <span class="muted">· {{ $analysis->dataset?->name }} · <span class="status status-{{ $analysis->status->value }}">{{ $analysis->status->value }}</span></span>
                    </li>
                @endforeach
            </ul>
        </section>
    @endif
@endsection
