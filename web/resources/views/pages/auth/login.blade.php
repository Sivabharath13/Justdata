@extends('layouts.auth')

@section('title', 'Log in')

@section('content')
    <h1>Welcome back</h1>
    <p class="muted">Log in to ask your data a question.</p>

    <form method="POST" action="{{ route('login') }}" class="form" novalidate>
        @csrf

        <label for="email">Email</label>
        <input id="email" name="email" type="email" value="{{ old('email') }}" required autofocus autocomplete="username">
        @error('email') <p class="field-error">{{ $message }}</p> @enderror

        <label for="password">Password</label>
        <input id="password" name="password" type="password" required autocomplete="current-password">
        @error('password') <p class="field-error">{{ $message }}</p> @enderror

        <button type="submit" class="button">Log in</button>
    </form>

    <p class="muted small">No account yet? <a href="{{ route('register') }}">Create one</a></p>
@endsection
