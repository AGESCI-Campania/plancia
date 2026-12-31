<script setup lang="ts">
/** «Testo più grande e spaziato»: preferenza di questo dispositivo, vale per tutta Plancia. */
import { useId } from 'vue'

import { letturaFacile } from '@/composables/letturaFacile'

const id = useId()
</script>

<template>
  <div>
    <div class="form-field plancia-interruttore">
      <input :id="id" v-model="letturaFacile" type="checkbox" class="check" :aria-describedby="`${id}-aiuto`" />
      <label :for="id" class="fw-semibold">Testo più grande e spaziato</label>
    </div>
    <p :id="`${id}-aiuto`" class="form-text mt-0">
      Per leggere con meno fatica. Vale per tutta Plancia, su questo dispositivo.
    </p>
  </div>
</template>
