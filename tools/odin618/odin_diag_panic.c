// SPDX-License-Identifier: GPL-2.0-only
/*
 * Odin test-kernel diagnostic trigger. This is intentionally opt-in:
 *   odin.debug_panic=1
 * Holding the physical gpio-keys volume-up key continuously for ten seconds
 * triggers a kernel panic. Use only in a disposable fastboot-boot test image.
 * The stock cmdline configures mtdoops with dump_oops=0; in Linux 6.18 this
 * still persists panic records and only skips ordinary oops records.
 *
 * This helper does not render text on the display. It only triggers a panic so
 * the MTD Oops backend can persist the kernel log for extraction after reboot.
 */
#include <linux/atomic.h>
#include <linux/init.h>
#include <linux/input.h>
#include <linux/input/handler.h>
#include <linux/jiffies.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/workqueue.h>

#define ODIN_PANIC_HOLD_SECONDS 10

static bool odin_debug_panic_enabled;
static atomic_t odin_volume_up_down = ATOMIC_INIT(0);
static struct delayed_work odin_panic_work;

static int __init odin_debug_panic_setup(char *arg)
{
	odin_debug_panic_enabled = arg && !strcmp(arg, "1");
	return 1;
}
__setup("odin.debug_panic=", odin_debug_panic_setup);

static void odin_panic_work_fn(struct work_struct *work)
{
	if (odin_debug_panic_enabled && atomic_read(&odin_volume_up_down)) {
		pr_emerg("odin-diag-panic: volume-up held for %d seconds; triggering diagnostic panic\n",
			 ODIN_PANIC_HOLD_SECONDS);
		panic("odin diagnostic panic (volume-up hold)");
	}
}

static void odin_input_event(struct input_handle *handle,
			     unsigned int type, unsigned int code, int value)
{
	if (type != EV_KEY || code != KEY_VOLUMEUP)
		return;

	if (value == 1) {
		if (atomic_cmpxchg(&odin_volume_up_down, 0, 1) == 0 &&
		    odin_debug_panic_enabled)
			schedule_delayed_work(&odin_panic_work,
					      ODIN_PANIC_HOLD_SECONDS * HZ);
	} else if (value == 0) {
		atomic_set(&odin_volume_up_down, 0);
		cancel_delayed_work(&odin_panic_work);
	}
}

static int odin_input_connect(struct input_handler *handler,
			      struct input_dev *dev,
			      const struct input_device_id *id)
{
	struct input_handle *handle;
	int ret;

	/* Restrict the trigger to the physical gpio-keys device. */
	if (!dev->name || strcmp(dev->name, "gpio-keys"))
		return -ENODEV;

	handle = kzalloc(sizeof(*handle), GFP_KERNEL);
	if (!handle)
		return -ENOMEM;

	handle->dev = dev;
	handle->handler = handler;
	handle->name = "odin-diag-panic";

	ret = input_register_handle(handle);
	if (ret)
		goto err_free;

	ret = input_open_device(handle);
	if (ret)
		goto err_unregister;

	return 0;

err_unregister:
	input_unregister_handle(handle);
err_free:
	kfree(handle);
	return ret;
}

static void odin_input_disconnect(struct input_handle *handle)
{
	atomic_set(&odin_volume_up_down, 0);
	cancel_delayed_work(&odin_panic_work);
	input_close_device(handle);
	input_unregister_handle(handle);
	kfree(handle);
}

static const struct input_device_id odin_input_ids[] = {
	{
		.flags = INPUT_DEVICE_ID_MATCH_EVBIT | INPUT_DEVICE_ID_MATCH_KEYBIT,
		.evbit = { [BIT_WORD(EV_KEY)] = BIT_MASK(EV_KEY) },
		.keybit = { [BIT_WORD(KEY_VOLUMEUP)] = BIT_MASK(KEY_VOLUMEUP) },
	},
	{ },
};

static struct input_handler odin_input_handler = {
	.event = odin_input_event,
	.connect = odin_input_connect,
	.disconnect = odin_input_disconnect,
	.name = "odin-diag-panic",
	.id_table = odin_input_ids,
};

static int __init odin_diag_panic_init(void)
{
	INIT_DELAYED_WORK(&odin_panic_work, odin_panic_work_fn);
	if (!odin_debug_panic_enabled) {
		pr_info("odin-diag-panic: disabled; pass odin.debug_panic=1 to arm\n");
		return 0;
	}

	pr_warn("odin-diag-panic: ARMED; holding physical volume-up for 10 seconds will panic/reboot this test boot\n");
	return input_register_handler(&odin_input_handler);
}
late_initcall(odin_diag_panic_init);

static void __exit odin_diag_panic_exit(void)
{
	input_unregister_handler(&odin_input_handler);
	cancel_delayed_work_sync(&odin_panic_work);
}
module_exit(odin_diag_panic_exit);

MODULE_DESCRIPTION("Odin test-kernel opt-in volume-up diagnostic panic trigger");
MODULE_LICENSE("GPL");
