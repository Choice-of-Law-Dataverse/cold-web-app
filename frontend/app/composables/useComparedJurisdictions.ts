import { onMounted, ref, watch } from "vue";
import type { Ref } from "vue";
import { useRoute } from "vue-router";
import type { JurisdictionOption } from "@/types/analyzer";

/**
 * The jurisdictions added to a comparison, kept in the `compare` parameters of
 * the address so that the comparison can be shared. A shared address names
 * only codes, so they are looked up as soon as `available` has loaded.
 */
export function useComparedJurisdictions(
  available: Readonly<Ref<JurisdictionOption[] | undefined>>,
  hash: string,
  primaryCode?: string,
) {
  const route = useRoute();
  const compared = ref<JurisdictionOption[]>([]);

  onMounted(() => {
    const codes = new Set(
      [route.query.compare]
        .flat()
        .filter((code): code is string => Boolean(code))
        .map((code) => code.toUpperCase()),
    );
    if (codes.size === 0) return;
    if (primaryCode) codes.delete(primaryCode.toUpperCase());

    let restored = false;
    watch(
      available,
      (jurisdictions) => {
        if (restored || !jurisdictions) return;
        restored = true;
        compared.value = [...codes].flatMap(
          (code) =>
            jurisdictions.find((j) => j.coldId?.toUpperCase() === code) ?? [],
        );
      },
      { immediate: true },
    );
  });

  /**
   * Uses the history API, as the router would scroll to the top. The entry
   * keeps the router's state, with the new address as its own: without it the
   * router takes the next page for a step back and forgets the comparison.
   */
  watch(
    compared,
    (jurisdictions) => {
      const url = new URL(window.location.href);
      url.searchParams.delete("compare");
      for (const { coldId } of jurisdictions) {
        if (coldId) url.searchParams.append("compare", coldId);
      }
      url.hash = hash;
      const current = `${url.pathname}${url.search}${url.hash}`;
      window.history.replaceState(
        { ...window.history.state, current },
        "",
        current,
      );
    },
    { deep: true },
  );

  return compared;
}
