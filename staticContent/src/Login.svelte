<script>
	import Logo from './components/Logo.svelte';
	import Panel from './components/Panel.svelte';
	import { fetchMetadata } from './metadata';
	import { fade } from 'svelte/transition';
	import Spinner from 'svelte-spinner';
	import { Textfield, Button, Checkbox } from 'svelte-mui';
	import OauthSecurity from './components/OauthSecurity.svelte';

	const params = new URLSearchParams(location.search);
	const metadataPromise = fetchMetadata();
	const fadeDuration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 150;
	const fallbackError = 'Noe gikk galt. Prøv igjen om litt.';
	const STATES = {
		login: 'LOGIN',
		sendingEmail: 'SENDING_EMAIL',
		passwordLogin: 'PASSWORD_LOGIN',
		code: 'CODE',
		resendingCode: 'RESENDING_CODE',
		verifyingCode: 'VERIFYING_CODE',
		terms: 'TERMS',
		acceptingTerms: 'ACCEPTING_TERMS',
		redirecting: 'REDIRECTING'
	};
	const SCREENS = {
		[STATES.login]: 'login',
		[STATES.sendingEmail]: 'login',
		[STATES.passwordLogin]: 'login',
		[STATES.code]: 'code',
		[STATES.resendingCode]: 'code',
		[STATES.verifyingCode]: 'code',
		[STATES.terms]: 'terms',
		[STATES.acceptingTerms]: 'terms',
		[STATES.redirecting]: 'redirecting'
	};

	let currentLoginState = STATES.login;
	let username = '';
	let password = '';
	let email = '';
	let challengeEmail = '';
	let challengeUuid = null;
	let code = Array(7).fill('');
	let digitInputs = [];
	let tosAccepted = false;
	let emailError = '';
	let passwordError = '';
	let challengeError = '';
	let notice = '';

	$: loginScreen = SCREENS[currentLoginState];
	$: busy = ![STATES.login, STATES.code, STATES.terms].includes(currentLoginState);

	async function postJson(url, payload) {
		const response = await fetch(url, {
			method: 'POST',
			body: JSON.stringify(payload),
			headers: { 'Content-Type': 'application/json' }
		});
		const data = await response.json();
		return { response, data };
	}

	function responseError(data) {
		return data && typeof data.error === 'string' ? data.error : fallbackError;
	}

	function redirectToClient(data) {
		if (!data || typeof data.code !== 'string' || !data.code) {
			throw new Error(fallbackError);
		}
		const redirectUri = new URL(params.get('redirect_uri'));
		redirectUri.searchParams.set('code', data.code);
		if (params.has('state')) {
			redirectUri.searchParams.set('state', params.get('state'));
		}
		currentLoginState = STATES.redirecting;
		window.location.assign(redirectUri.toString());
	}

	async function sendEmail(resend = false) {
		const previousState = resend ? STATES.code : STATES.login;
		if (currentLoginState !== previousState) return;

		const requestedEmail = resend ? challengeEmail : email.trim();
		currentLoginState = resend ? STATES.resendingCode : STATES.sendingEmail;
		emailError = '';
		passwordError = '';
		challengeError = '';
		notice = '';
		try {
			const { response, data } = await postJson('/user/email_challenge', { email: requestedEmail });
			if (!response.ok) {
				if (resend) challengeError = responseError(data);
				else emailError = responseError(data);
				currentLoginState = previousState;
				return;
			}
			if (!data || typeof data.uuid !== 'string' || !data.uuid) {
				throw new Error(fallbackError);
			}
			challengeUuid = data.uuid;
			challengeEmail = requestedEmail;
			email = requestedEmail;
			code = Array(7).fill('');
			tosAccepted = false;
			notice = resend ? 'Vi har sendt deg en ny kode. Bruk koden fra den nyeste e-posten.' : '';
			currentLoginState = STATES.code;
		} catch (error) {
			if (resend) challengeError = fallbackError;
			else emailError = fallbackError;
			currentLoginState = previousState;
		}
	}

	async function submitChallenge() {
		const previousState = currentLoginState;
		if (![STATES.code, STATES.terms].includes(previousState)) return;
		const acceptingTerms = previousState === STATES.terms;
		if (acceptingTerms && !tosAccepted) return;

		challengeError = '';
		notice = '';
		const submittedCode = code.join('');
		if (!/^[0-9]{7}$/.test(submittedCode)) {
			challengeError = 'Skriv inn koden fra e-posten.';
			return;
		}
		currentLoginState = acceptingTerms ? STATES.acceptingTerms : STATES.verifyingCode;
		try {
			const { response, data } = await postJson(`/email_challenge/${challengeUuid}/respond`, {
				code: submittedCode,
				accepted_tos: acceptingTerms && tosAccepted
			});
			if (response.ok) {
				redirectToClient(data);
			} else if (data && data.tos_required === true) {
				tosAccepted = false;
				currentLoginState = STATES.terms;
			} else {
				challengeError = responseError(data);
				currentLoginState = previousState;
			}
		} catch (error) {
			challengeError = fallbackError;
			currentLoginState = previousState;
		}
	}

	async function handleLogin() {
		if (currentLoginState !== STATES.login) return;
		currentLoginState = STATES.passwordLogin;
		emailError = '';
		passwordError = '';
		try {
			const { response, data } = await postJson('/oauth/auth', { login: username, password });
			if (response.ok) {
				redirectToClient(data);
			} else {
				passwordError = responseError(data);
				currentLoginState = STATES.login;
			}
		} catch (error) {
			passwordError = fallbackError;
			currentLoginState = STATES.login;
		}
	}

	function changeEmail() {
		if (currentLoginState !== STATES.code) return;
		challengeUuid = null;
		challengeEmail = '';
		code = Array(7).fill('');
		tosAccepted = false;
		emailError = '';
		passwordError = '';
		challengeError = '';
		notice = '';
		currentLoginState = STATES.login;
	}

	function backToCode() {
		if (currentLoginState !== STATES.terms) return;
		tosAccepted = false;
		challengeError = '';
		currentLoginState = STATES.code;
	}

	function enterDigits(index, text) {
		const digits = text.replace(/\D/g, '').slice(0, 7);
		// A full pasted or autofilled code fills every box, whichever box it landed in
		const start = digits.length === 7 ? 0 : index;
		code[index] = '';
		for (let offset = 0; offset < digits.length && start + offset < 7; offset++) {
			code[start + offset] = digits[offset];
		}
		if (digits) digitInputs[Math.min(start + digits.length, 6)].focus();
	}

	function eraseDigit(event, index) {
		if (event.key !== 'Backspace' || code[index] || index === 0) return;
		event.preventDefault();
		code[index - 1] = '';
		digitInputs[index - 1].focus();
	}

	function disableStep(event) {
		// Fading screens should not accept clicks or keyboard input.
		event.currentTarget.inert = true;
	}

	function focusStep(event) {
		const step = event.currentTarget;
		step.inert = false;
		const target = step.querySelector('input:not(:disabled)') || step.querySelector('h1');
		if (target) target.focus();
	}
</script>

<main>
	{#await metadataPromise}
		<div class="spinnerContainer">
			<Spinner
				size="50"
				speed="750"
				color="#999"
				thickness="2"
				gap="40"
			/>
		</div>
	{:then metadata} 
	<Logo url={metadata["logo"]}/>
	<div class="divider"> </div>
	<Panel>
		<OauthSecurity>
			<div class="loginSteps" aria-busy={busy}>
				{#key loginScreen}
					<div
						class="loginStep"
						in:fade={{ duration: fadeDuration, delay: fadeDuration }}
						out:fade={{ duration: fadeDuration }}
						on:introstart={disableStep}
						on:outrostart={disableStep}
						on:introend={focusStep}
					>
						{#if loginScreen === 'login'}
							<div class="primaryAction">
								<h1 class="loginHeading" tabindex="-1">Skriv inn e-postadressen din, så sender vi deg en kode</h1>
								<form id="emailLoginForm" on:submit|preventDefault={() => sendEmail()}>
									<Textfield
										type="email"
										name="email"
										autocomplete="email"
										required
										disabled={busy}
										bind:value={email}
										label="E-postadresse"
									/>
								</form>
								{#if emailError}<p class="error" role="alert">{emailError}</p>{/if}
								{#if currentLoginState === STATES.sendingEmail}
									<div class="spinnerContainer" role="status" aria-label="Sender e-post">
										<Spinner size="50" speed="750" color="#999" thickness="2" gap="40" />
									</div>
								{:else}
									<Button color="primary" raised=true fullWidth=true disabled={busy} form="emailLoginForm" type="submit">Send meg en e-post</Button>
								{/if}
							</div>
							<div class="orDivider"><span>eller logg inn med passord</span></div>
							<form id="loginForm" on:submit|preventDefault={handleLogin}>
								<Textfield
									name="username"
									autocomplete="username"
									required
									disabled={busy}
									bind:value={username}
									label="E-postadresse"
									message="Skriv inn e-postadressen du registrerte med"
								/>
								<Textfield
									type="password"
									name="password"
									autocomplete="current-password"
									required
									disabled={busy}
									bind:value={password}
									label="Passord"
								/>
							</form>
							{#if passwordError}<p class="error" role="alert">{passwordError}</p>{/if}
							{#if currentLoginState === STATES.passwordLogin}
								<div class="spinnerContainer" role="status" aria-label="Logger inn">
									<Spinner size="50" speed="750" color="#999" thickness="2" gap="40" />
								</div>
							{:else}
								<Button color="primary" outlined=true fullWidth=true disabled={busy} form="loginForm" type="submit">Logg inn</Button>
							{/if}
							<p class="forgot"><a href={"forgot.html?client_id=" + encodeURIComponent(params.get('client_id')) + "&redirect_uri=" + encodeURIComponent(params.get('redirect_uri'))}>Glemt passord?</a></p>
						{:else if loginScreen === 'code'}
							<h1 tabindex="-1">Skriv inn koden</h1>
							<p class="lead">Vi har sendt en innloggingskode til <b>{challengeEmail}</b>. Sjekk innboksen din.</p>
							<form id="codeForm" on:submit|preventDefault={submitChallenge}>
								<div class="digits" role="group" aria-label="Innloggingskode, sju siffer">
									{#each code as digit, index}
										<input
											class="digit"
											type="text"
											inputmode="numeric"
											pattern="[0-9]*"
											autocomplete={index === 0 ? 'one-time-code' : 'off'}
											aria-label={`Siffer ${index + 1} av 7`}
											disabled={busy}
											value={digit}
											bind:this={digitInputs[index]}
											on:focus={(event) => event.target.select()}
											on:input={(event) => enterDigits(index, event.target.value)}
											on:keydown={(event) => eraseDigit(event, index)}
										/>
									{/each}
								</div>
								<p class="hint">Skriv inn den sjusifrede koden fra e-posten</p>
							</form>
							{#if challengeError}<p class="error" role="alert">{challengeError}</p>{/if}
							{#if notice}<p role="status">{notice}</p>{/if}
							{#if busy}
								<div class="spinnerContainer" role="status" aria-label={currentLoginState === STATES.resendingCode ? 'Sender ny kode' : 'Sjekker koden'}>
									<Spinner size="50" speed="750" color="#999" thickness="2" gap="40" />
								</div>
							{:else}
								<Button color="primary" raised=true fullWidth=true form="codeForm" type="submit">Verifiser</Button>
							{/if}
							<div class="secondaryActions">
								<Button color="primary" disabled={busy} type="button" on:click={() => sendEmail(true)}>Send ny kode</Button>
								<Button color="primary" disabled={busy} type="button" on:click={changeEmail}>Endre e-post</Button>
							</div>
						{:else if loginScreen === 'terms'}
							<h1 tabindex="-1">Godta brukervilkårene</h1>
							<p class="lead">Før du kan lage konto og logge inn for første gang, må du godta brukervilkårene.</p>
							<form id="termsForm" on:submit|preventDefault={submitChallenge}>
								<Checkbox disabled={busy} bind:checked={tosAccepted}>Jeg godtar brukervilkårene for {metadata["name"]}</Checkbox>
								<p>Brukervilkår, inkludert hvordan vi behandler informasjonen du gir oss, finner du <a href="tos.html" target="_blank" rel="noopener noreferrer">her.</a></p>							</form>
							{#if challengeError}<p class="error" role="alert">{challengeError}</p>{/if}
							{#if busy}
								<div class="spinnerContainer" role="status" aria-label="Logger inn">
									<Spinner size="50" speed="750" color="#999" thickness="2" gap="40" />
								</div>
							{:else}
								<Button color="primary" raised=true fullWidth=true disabled={!tosAccepted} form="termsForm" type="submit">Godta og logg inn</Button>
							{/if}
							<div class="secondaryActions">
								<Button color="primary" disabled={busy} type="button" on:click={backToCode}>Tilbake til koden</Button>
							</div>
						{:else}
							<h1 tabindex="-1">Logger deg inn</h1>
							<div class="spinnerContainer" role="status" aria-label="Logger inn">
								<Spinner size="50" speed="750" color="#999" thickness="2" gap="40" />
							</div>
						{/if}
					</div>
				{/key}
			</div>
		</OauthSecurity>
	</Panel>
	{:catch error}
		<h1>Feil</h1>
		<p>Fikk ikke lastet siden. Prøv på nytt om et par minutter</p>
	{/await}
</main>

<style>
	main {
		display: flex;
		align-items: center;	
		flex-direction: column;

		width: 100%;
	}
	h1 {
		font-weight: 400;
		margin: 0 0 0.5em 0;
		text-align: center;
	}

	.lead {
		margin: 0 0 1.5em 0;
		text-align: center;
		color: #555;
	}

	.loginHeading {
		font-size: 1.25rem;
		line-height: 1.4;
		margin-bottom: 1em;
	}

	.primaryAction {
		margin-bottom: 2em;
	}

	.loginSteps {
		display: grid;
		width: 100%;
	}

	.loginStep {
		grid-area: 1 / 1;
		min-width: 0;
	}

	.secondaryActions {
		display: flex;
		justify-content: center;
		flex-wrap: wrap;
		gap: 0.5em;
		margin-top: 1em;
	}

	.digits {
		display: grid;
		grid-template-columns: repeat(7, minmax(0, 1fr));
		gap: 0.4em;
		margin: 0.5em 0;
	}

	.digit {
		min-width: 0;
		height: 3.5rem;
		padding: 0;
		margin: 0;

		border: 1px solid #ccc;
		border-radius: 6px;
		background: #f4f4f4;

		text-align: center;
		font-size: 1.6rem;
		font-weight: 600;
		font-variant-numeric: tabular-nums;
	}
	.digit:focus {
		outline: none;
		border-color: #1976d2;
		background: #fff;
	}

	.hint {
		margin: 0;
		color: #777;
		font-size: 0.85em;
		text-align: center;
	}

	.lead b {
		overflow-wrap: anywhere;
	}

	.orDivider {
		display: flex;
		align-items: center;
		gap: 1em;
		margin: 0 0 1em 0;

		color: #777;
		font-size: 0.9em;
	}
	.orDivider::before,
	.orDivider::after {
		content: "";
		flex: 1;
		border-bottom: 1px solid #ddd;
	}

	form {
		margin-bottom: 1em;
	}

	.forgot {
		margin: 1em 0 0 0;
		text-align: center;
		font-size: 0.9em;
	}

	.spinnerContainer {
		width: 100%;
		display: flex;
		align-items: center;
		flex-direction: column;
	}

	.divider {
		height: 2em;
	}
	.error {
		color:#d42b2b;
		margin: 0 0 1em 0;
	}
	
</style>
