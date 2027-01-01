<script lang="ts">
    import { debounce, FOCUSABLE, trapTab } from "../js/net.js"
    import type { Reference } from "./types"

    // Add-reference modal: search an existing reference by URL or label, pick a rulebook reference,
    // or create a new one. Errors show inline (a toast behind the overlay would be unreadable). On a
    // successful choice it calls onAdd(reference) — the caller appends the [uid] marker to the ruling.
    let { rulebook, onAdd, onClose }: {
        rulebook: Reference[]
        onAdd: (ref: Reference) => void
        onClose: () => void
    } = $props()

    let url = $state("")
    let label = $state("")
    let urlReadonly = $state(false)
    let labelReadonly = $state(false)
    let urlError = $state("")
    let existing = $state<Reference | null>(null) // set → offer "Add existing", else "Add new"
    let usageCount = $state<number | null>(null)
    let computed = $state("") // the id the server proposed, to tell it from one the editor typed
    let rbk = $state("")

    $effect(() => {
        const uid = existing?.uid
        usageCount = null
        if (!uid) return
        let cancelled = false
        const prop = new URLSearchParams(window.location.search).get("prop")
        fetch(`/api/reference/${encodeURIComponent(uid)}`, {
            headers: prop ? { "X-Proposal": prop } : undefined,
        })
            .then((r) => (r.ok ? r.json() : null))
            .then((data) => {
                if (!cancelled && data && Array.isArray(data.rulings)) usageCount = data.rulings.length
            })
            .catch(() => { /* ignore transient lookup errors */ })
        return () => { cancelled = true }
    })

    function referenceHref(uid: string): string {
        const prop = new URLSearchParams(window.location.search).get("prop")
        return `references.html?uid=${encodeURIComponent(uid)}${prop ? `&prop=${encodeURIComponent(prop)}` : ""}`
    }

    async function search(body: Record<string, string>): Promise<Response> {
        return fetch("/api/reference/search", {
            method: "post",
            headers: { "content-type": "application/json" },
            body: JSON.stringify(body),
        })
    }

    const onUrlInput = debounce(async () => {
        urlError = ""
        rbk = ""
        try {
            const r = await search({ url })
            if (r.ok) {
                const data = await r.json()
                if (data.computed_uid) {
                    // Not readonly, unlike the resolved reference below: a computed id is only a
                    // proposal, and the one the editor wants is often not it.
                    label = data.computed_uid
                    computed = data.computed_uid
                    labelReadonly = false
                    existing = null
                } else {
                    label = data.reference.uid
                    labelReadonly = true
                    existing = data.reference
                }
            } else if (r.status === 400) {
                urlError = (await r.json())[0] ?? "Invalid URL"
                label = ""
                labelReadonly = true
                existing = null
            } else {
                if (labelReadonly || (computed && label === computed)) {
                    label = ""
                    labelReadonly = false
                }
                existing = null
            }
        } catch { /* ignore transient search errors */ }
    })

    const onLabelInput = debounce(async () => {
        if (!urlReadonly && url) return // a free-form URL drives the search instead
        rbk = ""
        try {
            const r = await search({ uid: label })
            if (r.ok) {
                const data = await r.json()
                url = data.reference.url
                urlReadonly = true
                existing = data.reference
            } else {
                if (urlReadonly) { url = ""; urlReadonly = false }
                existing = null
            }
        } catch { /* ignore transient search errors */ }
    })

    function onRbk() {
        const ref = rulebook.find((r) => r.uid === rbk)
        if (ref) {
            label = ref.uid
            labelReadonly = false
            url = ref.url
            urlReadonly = true
            existing = ref
        } else {
            if (label.startsWith("RBK")) label = ""
            if (urlReadonly) { url = ""; urlReadonly = false; existing = null }
        }
    }

    async function addNew() {
        try {
            const r = await fetch("/api/reference", {
                method: "post",
                headers: { "content-type": "application/json" },
                body: JSON.stringify({ uid: label, url }),
            })
            if (!r.ok) { urlError = (await r.json())[0] ?? "Error"; return }
            onAdd(await r.json())
        } catch (e: any) {
            urlError = e.message
        }
    }

    function dialog(node: HTMLElement) {
        ;(node.querySelector<HTMLElement>("input, textarea, select") ?? node.querySelector<HTMLElement>(FOCUSABLE))?.focus()
        const onKey = (e: KeyboardEvent) => trapTab(e, node)
        node.addEventListener("keydown", onKey)
        return { destroy: () => node.removeEventListener("keydown", onKey) }
    }
</script>

<div class="modal" role="presentation" onclick={(e) => { if (e.target === e.currentTarget) onClose() }}>
    <div class="modal__dialog" role="dialog" aria-modal="true" aria-labelledby="refModalTitle" use:dialog>
        <div class="modal__header">
            <h1 class="modal__title" id="refModalTitle">Add reference</h1>
            <button type="button" class="modal__close" aria-label="Close" onclick={onClose}>&times;</button>
        </div>
        <div class="modal__body">
            <p class="text-sm text-text-muted">Provide a URL or label to search for an existing reference.</p>
            <input type="text" class="input" placeholder="URL" bind:value={url} readonly={urlReadonly}
                oninput={onUrlInput} title="Direct link to a rules director message">
            {#if urlError}<div class="text-sm text-state-deleted">{urlError}</div>{/if}
            <input type="text" class="input" placeholder="Label" bind:value={label} readonly={labelReadonly}
                oninput={onLabelInput} title="Author trigram followed by date (YYYYMMDD)">
            <div class="text-xs text-text-muted">Example: "ANK 20240224" (suffix, if any, is computed)</div>
            {#if existing && usageCount !== null}
            <div class="text-xs text-text-muted">
                {#if usageCount === 0}
                Not used in any ruling yet.
                {:else}
                Used in <a href={referenceHref(existing.uid)} target="_blank" rel="noopener">{usageCount} {usageCount === 1 ? "ruling" : "rulings"} →</a>
                {/if}
            </div>
            {/if}
            <hr class="border-hairline">
            <select class="input" bind:value={rbk} onchange={onRbk} aria-label="Select Rulebook reference">
                <option value="">— Or choose a Rulebook reference —</option>
                {#each rulebook as ref (ref.uid)}
                <option value={ref.uid}>{ref.uid.slice(4)}</option>
                {/each}
            </select>
        </div>
        <div class="modal__footer">
            <button type="button" class="btn btn-secondary" onclick={onClose}>Cancel</button>
            {#if existing}
            <button type="button" class="btn btn-success" onclick={() => onAdd(existing!)}>Add existing reference</button>
            {:else}
            <button type="button" class="btn btn-primary" disabled={!url || !label} onclick={addNew}>Add new reference</button>
            {/if}
        </div>
    </div>
</div>

<svelte:window onkeydown={(e) => { if (e.key === "Escape") onClose() }} />
