<script setup lang="ts">
// Primo elemento a fuoco dei layout: porta il focus al <main id="contenuto">, senza toccare l'URL.
function salta(): void {
  document.getElementById('contenuto')?.focus()
}
</script>

<template>
  <a href="#contenuto" class="plancia-salta" @click.prevent="salta">Salta al contenuto</a>
</template>
