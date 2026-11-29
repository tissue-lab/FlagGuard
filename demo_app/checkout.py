from flagsmith import Flagsmith


def render_checkout_button(flagsmith: Flagsmith, user_id: str) -> str:
    flag = flagsmith.get_experiment_flag("checkout_cta", identifier=user_id)
    if flag.value == "buy_now":
        return "<button class='cta-primary'>Buy Now - Instant Checkout</button>"
    return "<button class='cta-default'>Proceed to Checkout</button>"