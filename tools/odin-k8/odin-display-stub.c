// SPDX-License-Identifier: GPL-2.0-only
/*
 * Minimal notifier provider for temporary Odin K8 input-validation boots.
 * The compatible legacy Qualcomm display techpack is not part of this kernel
 * configuration; no notifier events are generated. Registration succeeds so
 * the FTS input driver can initialize, and unregister remains a no-op-safe
 * blocking-notifier operation.
 */
#include <linux/module.h>
#include <linux/notifier.h>
#include <linux/types.h>
#include <drm/mi_disp_notifier.h>

static BLOCKING_NOTIFIER_HEAD(odin_k8_display_chain);

int mi_disp_register_client(struct notifier_block *nb)
{
	return blocking_notifier_chain_register(&odin_k8_display_chain, nb);
}
EXPORT_SYMBOL(mi_disp_register_client);

int mi_disp_unregister_client(struct notifier_block *nb)
{
	return blocking_notifier_chain_unregister(&odin_k8_display_chain, nb);
}
EXPORT_SYMBOL(mi_disp_unregister_client);

int mi_disp_notifier_call_chain(unsigned long val, void *v)
{
	return blocking_notifier_call_chain(&odin_k8_display_chain, val, v);
}
EXPORT_SYMBOL(mi_disp_notifier_call_chain);

int mi_disp_set_fod_queue_work(u32 fod_btn, bool from_touch)
{
	return 0;
}
EXPORT_SYMBOL(mi_disp_set_fod_queue_work);

MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Odin K8 temporary display notifier shim");
