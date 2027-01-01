<script setup lang="ts">
/** Home di chi non ha un ruolo valido: mai avuto, revocato o scaduto. */
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="plancia-colonna">
    <h1 class="mb-3">Il tuo account non ha un ruolo attivo</h1>
    <p>Per questo non vedi i diari. Può succedere quando il ruolo è scaduto o non è ancora stato assegnato.</p>
    <p>Se hai ricevuto un invito per email, apri il link che contiene. Altrimenti scrivi alla Segreteria regionale.</p>
    <RouterLink to="/helpdesk/nuovo" class="btn btn-solid theme-primary">Scrivi alla Segreteria</RouterLink>
  </div>
</template>
