"""Helper to add the HEIGIT logo as a brand mark to indicator figures."""

import base64

import plotly.graph_objects as go

# Source: heigit-logo.svg (viewBox "26 76 178 73" -> width 178, height 73)
_LOGO_SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" id="Ebene_1" x="0px" y="0px" viewBox="26 76 178 73" style="enable-background:new 26 76 178 73;" xml:space="preserve"><style type="text/css">	.st0{fill:#CB2535;}	.st1{fill:#010101;}	.st2{fill:none;}</style><g id="layer1">	<g id="g5892-7">		<g id="g5888-5">			<path id="path5886-3" class="st0" d="M96.2,77.9c-0.3,0-0.5,0-0.8,0c-2.2,0.2-3.7,2.2-3.4,4.4c0.1,0.6,0.3,1.1,0.5,1.6L79.1,101    c-0.3-0.2-0.7-0.3-1.2-0.3c-1,0.1-1.8,1.1-1.6,2.1c0.1,1.1,1.1,1.8,2.1,1.6c0.8-0.1,1.4-0.6,1.6-1.3l22.6,3.8    c0.3,2.5,2.6,4.2,5.1,3.9c2.6-0.3,4.3-2.6,4.1-5.1c-0.2-1.3-0.9-2.4-1.8-3.2l4.8-13.8c0.2,0,0.4,0.1,0.6,0c0.6-0.1,1-0.4,1.3-0.8    l9.1,4.7c-0.1,0.4-0.2,0.9-0.1,1.4c0.2,2.2,2.2,3.7,4.3,3.4c2.2-0.2,3.7-2.2,3.5-4.4c-0.2-2.2-2.2-3.7-4.4-3.4    c-0.9,0.1-1.7,0.5-2.2,1.1l-9.9-3.4c0-0.2,0.1-0.4,0-0.6c-0.1-1-1.1-1.8-2.1-1.6s-1.8,1.1-1.6,2.1c0.1,0.6,0.4,1.1,0.9,1.4    l-6.1,13.2c-0.4-0.1-0.8-0.1-1.3-0.1c-0.1,0-0.2,0-0.2,0l-8.4-16.5c1.3-0.8,2.1-2.3,1.9-3.9C99.6,79.5,98.1,78,96.2,77.9    L96.2,77.9L96.2,77.9L96.2,77.9z M94.4,85.4c0.6,0.2,1.3,0.4,2,0.3c0.3,0,0.6-0.1,0.8-0.2l7,17.1c-0.6,0.5-1,1.1-1.3,1.8l-22.9-2    v-0.2c-0.1-0.4-0.2-0.7-0.4-1L94.4,85.4L94.4,85.4L94.4,85.4z"></path>		</g>		<path id="path5890-3" class="st1" d="M109.2,114.1v31.2h-4v-31.2C105.2,114.1,109.2,114.1,109.2,114.1z M93.9,134.9l3.4,1.8   c-1.1,2.2-2.4,3.9-3.8,5.3c-1.4,1.3-3.1,2.4-4.9,3.1c-1.8,0.7-3.9,1-6.2,1c-5.1,0-9-1.7-11.9-5c-2.9-3.4-4.3-7.1-4.3-11.3   c0-4,1.2-7.5,3.6-10.6c3.1-3.9,7.2-5.9,12.3-5.9s9.5,2,12.7,6.1c2.2,2.8,3.4,6.4,3.4,10.7h-28c0.1,3.6,1.2,6.6,3.5,8.9   c2.2,2.3,5,3.5,8.3,3.5c1.6,0,3.1-0.3,4.6-0.8c1.5-0.6,2.8-1.3,3.8-2.2C91.5,138.4,92.7,136.9,93.9,134.9L93.9,134.9L93.9,134.9z    M93.9,126.5c-0.5-2.1-1.3-3.8-2.3-5.1c-1-1.3-2.3-2.3-4-3.1c-1.7-0.8-3.4-1.2-5.3-1.2c-3.1,0-5.7,1-7.9,2.9   c-1.6,1.4-2.8,3.6-3.6,6.5L93.9,126.5L93.9,126.5z M28.3,103.1h4.2v17.7H54v-17.7h4.2v42.2H54v-20.4H32.6v20.4h-4.2V103.1   L28.3,103.1z M191.8,112.2v33h-6.1v-33h-9.6v-5.9h25.5v5.9L191.8,112.2L191.8,112.2z M147.4,138.9V126h6.7v1.2c0,2.2,0,4.5,0,6.7   c0,1.5,0,2.9,0,4.4v3.1c0,0-0.7,0.7-1.4,1.2c-1.1,0.8-2.1,1.5-3.4,2c-3.1,1.4-6.5,2.1-9.9,2.1c-6.5,0-12.3-2-16.5-7   c-3.5-4.1-5.1-8.9-5.1-14.3c0-5.8,2-10.8,6.2-14.8c4.2-4.2,9.5-6,15.4-6c3.5,0,6.9,0.7,10.1,2.2c1.6,0.8,3.1,1.8,4.5,3l0.8,0.6   l-3.2,5.6l-1.1-1c-1.1-1.2-2.4-2-3.9-2.8c-2.2-1.1-4.6-1.5-7.1-1.5c-2.8,0-5.4,0.7-7.8,2c-2.3,1.3-4.2,3.1-5.5,5.4   c-1.4,2.4-2,4.9-2,7.7c0,4.2,1.4,7.8,4.4,10.8c3.1,3,6.9,4.3,11.1,4.3C142.4,140.8,145,140.2,147.4,138.9L147.4,138.9L147.4,138.9   z M164.1,106.3h6v38.9h-6V106.3L164.1,106.3z"></path>	</g></g><rect y="0" class="st2" width="229.9" height="229.9"></rect></svg>"""  # noqa: E501

# height / width of the logo's viewBox, used to keep the aspect ratio when scaling
_LOGO_ASPECT_RATIO = 73 / 178

HEIGIT_LOGO_SOURCE = "data:image/svg+xml;base64," + base64.b64encode(_LOGO_SVG).decode()


def add_logo(
    fig: go.Figure,
    *,
    x: float,
    y: float,
    xanchor: str = "right",
    yanchor: str = "bottom",
    sizex: float = 0.1,
    opacity: float = 0.8,
    xref: str = "paper",
    yref: str = "paper",
) -> None:
    """Add the HEIGIT logo to a figure as a small brand mark.

    Positioned with `xref`/`yref` coordinates (paper by default, spanning the
    whole figure including margins). `opacity` is intentionally below 1 so that
    data drawn underneath the logo (e.g. a bar reaching into the chosen corner)
    stays legible instead of being fully hidden.
    """
    fig.add_layout_image(
        dict(
            source=HEIGIT_LOGO_SOURCE,
            xref=xref,
            yref=yref,
            x=x,
            y=y,
            xanchor=xanchor,
            yanchor=yanchor,
            sizex=sizex,
            sizey=sizex * _LOGO_ASPECT_RATIO,
            sizing="contain",
            opacity=opacity,
            layer="above",
        )
    )
