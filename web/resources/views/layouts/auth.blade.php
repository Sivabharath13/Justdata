<!DOCTYPE html>
<html lang="{{ str_replace('_', '-', app()->getLocale()) }}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <title>@yield('title') · {{ config('app.name') }}</title>
    <link rel="stylesheet" href="{{ asset('css/app.css') }}">
</head>
<body>
<div class="auth">
    <aside class="auth-aside">
        <a class="brand" href="{{ route('login') }}">
            <span class="brand-mark"><x-icon name="sparkles" /></span>
            <span>{{ config('app.name') }}</span>
        </a>
        <div>
            <h2>Ask your data. Get an analyst's answer.</h2>
            <ul>
                <li><x-icon name="brain" /><span>An AI analyst picks and validates the right method for your question, then explains the result in plain words.</span></li>
                <li><x-icon name="shield" /><span>Every number is computed by code and checked against your data before you see it.</span></li>
                <li><x-icon name="chart" /><span>Charts, tables, assumptions and the full method, ready to share or print.</span></li>
            </ul>
        </div>
        <p class="foot">Your files stay private to your account.</p>
    </aside>

    <main class="auth-main">
        <section class="auth-card">
            <a class="brand" href="{{ route('login') }}"><span class="brand-mark"><x-icon name="sparkles" /></span><span>{{ config('app.name') }}</span></a>
            @yield('content')
        </section>
    </main>
</div>
</body>
</html>
