@extends('layouts.app')

@section('title', 'Home')

@push('scripts')
    <script type="module" src="{{ asset('js/pages/dashboard.js') }}"></script>
@endpush

@php($hour = (int) now()->format('G'))
@php($greeting = $hour < 12 ? 'Good morning' : ($hour < 18 ? 'Good afternoon' : 'Good evening'))
@php($tone = fn ($score) => $score === null ? '' : ($score >= 80 ? '' : ($score >= 60 ? 'ok' : 'poor')))

@section('content')
    <header class="page-header">
        <div class="titles">
            <h1>{{ $greeting }}, {{ $user->name }}</h1>
            <p class="subtitle">Upload a file, ask a question in plain words, get an analyst-grade answer.</p>
        </div>
        @unless ($aiReady ?? false)
            <a class="button button-secondary" href="{{ route('settings') }}"><x-icon name="brain" />Connect an AI model</a>
        @endunless
    </header>

    <div class="grid grid-4">
        <div class="card stat">
            <span class="stat-label"><x-icon name="database" />Datasets</span>
            <span class="stat-value">{{ number_format($stats['datasets']) }}</span>
        </div>
        <div class="card stat">
            <span class="stat-label"><x-icon name="message" />Questions answered</span>
            <span class="stat-value">{{ number_format($stats['answered']) }}</span>
        </div>
        <div class="card stat">
            <span class="stat-label"><x-icon name="layers" />Rows analysed</span>
            <span class="stat-value">{{ number_format($stats['rows']) }}</span>
        </div>
        <div class="card stat">
            <span class="stat-label"><x-icon name="shield" />Average data health</span>
            <span class="stat-value">{{ $stats['health'] !== null ? round($stats['health']) : '–' }}<span class="muted small">{{ $stats['health'] !== null ? ' / 100' : '' }}</span></span>
        </div>
    </div>

    <div class="section-title">Upload data</div>
    <form method="POST" action="{{ route('datasets.store') }}" enctype="multipart/form-data" id="upload-form">
        @csrf
        <label class="dropzone" id="dropzone">
            <input type="file" name="file" id="file-input" accept=".csv,.txt,.xlsx,.xls" required>
            <span class="icon-wrap"><x-icon name="upload" /></span>
            <strong id="drop-title">Drop a CSV or Excel file here, or click to choose</strong>
            <span class="muted small" id="drop-hint">.csv, .xlsx or .xls · up to {{ $maxUploadMb }} MB · private to your account</span>
        </label>
        @error('file') <p class="field-error" style="margin-top:.5rem">{{ $message }}</p> @enderror
        <div class="row" style="margin-top:.75rem" id="upload-actions" hidden>
            <span class="spacer"></span>
            <button type="submit" class="button"><x-icon name="upload" />Upload and profile</button>
        </div>
    </form>

    <div class="section-title">Your datasets</div>
    @if ($datasets->isEmpty())
        <div class="card empty">
            <span class="icon-wrap"><x-icon name="database" /></span>
            <h3>No datasets yet</h3>
            <p>Upload a file above. We read it, check its quality and suggest questions to ask.</p>
        </div>
    @else
        <div class="grid grid-3">
            @foreach ($datasets as $dataset)
                @php($ext = strtolower(pathinfo($dataset->name, PATHINFO_EXTENSION)))
                <a class="card dataset-card" href="{{ route('datasets.show', $dataset) }}">
                    <div class="top">
                        <span class="file-icon {{ $ext }}"><x-icon name="{{ in_array($ext, ['xlsx', 'xls'], true) ? 'table' : 'file' }}" /></span>
                        <div style="flex:1;min-width:0">
                            <div class="name">{{ $dataset->name }}</div>
                            <div class="facts">
                                @if ($dataset->isReady())
                                    {{ number_format($dataset->row_count) }} rows · {{ $dataset->col_count }} columns
                                @else
                                    Uploaded {{ $dataset->created_at->diffForHumans() }}
                                @endif
                            </div>
                        </div>
                        <span class="status status-{{ $dataset->status }}">{{ $dataset->status }}</span>
                    </div>
                    @if ($dataset->health_score !== null)
                        <div class="health-line">
                            <span>Health</span>
                            <div class="meter {{ $tone($dataset->health_score) }}"><span style="width: {{ (int) $dataset->health_score }}%"></span></div>
                            <strong>{{ $dataset->health_score }}</strong>
                        </div>
                    @endif
                </a>
            @endforeach
        </div>
    @endif

    @if ($analyses->isNotEmpty())
        <div class="section-title">Recent questions</div>
        <div class="card" style="padding: 0.4rem 1rem">
            <ul class="list">
                @foreach ($analyses as $analysis)
                    <li class="list-item">
                        <span class="lead-icon"><x-icon name="message" /></span>
                        <div class="grow">
                            <a class="title" href="{{ route('analyses.show', $analysis) }}">{{ $analysis->question }}</a>
                            <div class="sub">
                                {{ $analysis->dataset?->name ?? 'Deleted dataset' }}
                                @if ($analysis->plan) · {{ str_replace('_', ' ', $analysis->plan->chosen_method) }} @endif
                                · {{ $analysis->created_at->diffForHumans() }}
                            </div>
                        </div>
                        <span class="status status-{{ $analysis->status->value }}">{{ str_replace('_', ' ', $analysis->status->value) }}</span>
                    </li>
                @endforeach
            </ul>
        </div>
    @endif
@endsection
