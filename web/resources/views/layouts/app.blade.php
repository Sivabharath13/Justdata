<!DOCTYPE html>
<html lang="{{ str_replace('_', '-', app()->getLocale()) }}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <title>@yield('title') · {{ config('app.name') }}</title>
    <link rel="stylesheet" href="{{ asset('css/app.css') }}">
    @stack('scripts')
</head>
<body>
<div class="shell">
    <aside class="sidebar">
        <a class="brand" href="{{ route('dashboard') }}">
            <span class="brand-mark"><x-icon name="sparkles" /></span>
            <span>{{ config('app.name') }}</span>
        </a>

        <nav class="nav" aria-label="Main">
            <a href="{{ route('dashboard') }}" @class(['active' => request()->routeIs('dashboard')]) title="Home">
                <x-icon name="home" /><span class="label">Home</span>
            </a>
            <a href="{{ route('settings') }}" @class(['active' => request()->routeIs('settings')]) title="Settings">
                <x-icon name="settings" /><span class="label">AI &amp; settings</span>
            </a>

            @if (! empty($navDatasets) && $navDatasets->isNotEmpty())
                <div class="nav-group-title">Datasets</div>
                <div class="nav-datasets">
                    @foreach ($navDatasets as $navDataset)
                        <a href="{{ route('datasets.show', $navDataset) }}" @class(['active' => request()->route('dataset')?->id === $navDataset->id])>
                            <x-icon name="table" /><span class="name">{{ $navDataset->name }}</span>
                        </a>
                    @endforeach
                </div>
            @endif
        </nav>

        <div class="sidebar-footer">
            <a href="{{ route('settings') }}" class="chip {{ ($aiReady ?? false) ? 'badge-success' : '' }}" title="Which engine answers your questions">
                <x-icon name="brain" />{{ ($aiReady ?? false) ? 'AI analyst on' : 'Built-in rules' }}
            </a>
            <span class="user-email">{{ auth()->user()->email }}</span>
            <form method="POST" action="{{ route('logout') }}">
                @csrf
                <button type="submit" class="nav-button" title="Log out"><x-icon name="logout" /><span class="label">Log out</span></button>
            </form>
        </div>
    </aside>

    <main class="main">
        @if (session('status'))
            <div class="alert alert-success" role="status"><x-icon name="check" /><p>{{ session('status') }}</p></div>
        @endif
        @yield('content')
    </main>
</div>
</body>
</html>
