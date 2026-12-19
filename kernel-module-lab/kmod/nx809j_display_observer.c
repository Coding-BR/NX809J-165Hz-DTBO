// SPDX-License-Identifier: GPL-2.0-only
/*
 * Read-only display observer. It never changes panel settings or device trees.
 * The optional probe must be explicitly enabled with observe=1 at module load.
 */
#include <linux/atomic.h>
#include <linux/errno.h>
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/kprobes.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/string.h>
#include <linux/utsname.h>

#ifndef NX809J_EXPECTED_RELEASE
#error "Set NX809J_EXPECTED_RELEASE in the build configuration"
#endif

static bool observe;
static bool registered;
static atomic64_t calls = ATOMIC64_INIT(0);

module_param(observe, bool, 0400);
MODULE_PARM_DESC(observe, "Temporarily observe mode lookups; default false");

static int get_calls(char *buf, const struct kernel_param *kp)
{
	return scnprintf(buf, PAGE_SIZE, "%lld\n", atomic64_read(&calls));
}

static const struct kernel_param_ops calls_ops = {
	.get = get_calls,
};
module_param_cb(calls, &calls_ops, NULL, 0444);
MODULE_PARM_DESC(calls, "Number of observed mode lookup calls");

static int count_lookup(struct kprobe *probe, struct pt_regs *regs)
{
	atomic64_inc(&calls);
	return 0;
}

static struct kprobe lookup_probe = {
	.symbol_name = "msm_drm:dsi_display_find_mode",
	.pre_handler = count_lookup,
};

static int __init observer_init(void)
{
	int ret;

	if (strcmp(utsname()->release, NX809J_EXPECTED_RELEASE)) {
		pr_err("nx809j_observer: kernel release mismatch\n");
		return -EINVAL;
	}
	if (!observe) {
		pr_info("nx809j_observer: passive mode, no probe registered\n");
		return 0;
	}
	ret = register_kprobe(&lookup_probe);
	if (ret) {
		pr_err("nx809j_observer: kprobe registration failed: %d\n", ret);
		return ret;
	}
	registered = true;
	pr_info("nx809j_observer: read-only mode lookup probe registered\n");
	return 0;
}

static void __exit observer_exit(void)
{
	if (registered)
		unregister_kprobe(&lookup_probe);
}

module_init(observer_init);
module_exit(observer_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("NX809J read-only display mode lookup observer");
MODULE_VERSION("0.1.0");
